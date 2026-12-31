"""Training and cross-validation evaluation pipeline with sample weights and per-category violation models."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import StandardScaler

from .dataset import CATEGORY_KEYS, CATEGORY_LABELS_VI, build_training_dataset
from .features import FEATURE_LABELS_VI, FEATURE_NAMES

MODEL_VERSION = "2.0.0-adaptive-ensemble"

DEFAULT_ARTIFACT_DIR = Path(
    os.environ.get(
        "TIKTOK_GUARD_MODEL_DIR",
        str(Path(__file__).resolve().parents[3] / "artifacts" / "models"),
    )
)


class ScaledLogisticClassifier(ClassifierMixin, BaseEstimator):
    """StandardScaler + LogisticRegression estimator with native sample_weight support."""

    def __init__(self, max_iter: int = 1000, alpha: float = 1.0, random_state: int = 42):
        self.max_iter = max_iter
        self.alpha = alpha
        self.random_state = random_state

    def fit(self, X: np.ndarray, y: np.ndarray, sample_weight: Optional[np.ndarray] = None):
        self.scaler_ = StandardScaler()
        Xs = self.scaler_.fit_transform(X)
        self.lr_ = LogisticRegression(
            max_iter=self.max_iter,
            alpha=self.alpha,
            class_weight="balanced",
            random_state=self.random_state,
        )
        self.lr_.fit(Xs, y, sample_weight=sample_weight)
        self.classes_ = self.lr_.classes_
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.lr_.predict(self.scaler_.transform(X))

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return self.lr_.predict_proba(self.scaler_.transform(X))


def _build_ensemble(random_state: int = 42) -> VotingClassifier:
    gb = GradientBoostingClassifier(
        n_estimators=160,
        learning_rate=0.06,
        max_depth=3,
        subsample=0.85,
        random_state=random_state,
    )
    rf = RandomForestClassifier(
        n_estimators=200,
        max_depth=10,
        min_samples_leaf=3,
        class_weight="balanced_subsample",
        random_state=random_state,
    )
    lr = ScaledLogisticClassifier(max_iter=1000, alpha=1.0, random_state=random_state)
    return VotingClassifier(
        estimators=[("gb", gb), ("rf", rf), ("lr", lr)],
        voting="soft",
        weights=[0.45, 0.35, 0.20],
    )


def _extract_feature_importances(ensemble: VotingClassifier, X: np.ndarray, y: np.ndarray) -> List[Dict[str, Any]]:
    gb = ensemble.named_estimators_["gb"]
    rf = ensemble.named_estimators_["rf"]
    raw_imp = 0.55 * gb.feature_importances_ + 0.45 * rf.feature_importances_
    raw_imp = raw_imp / max(float(np.sum(raw_imp)), 1e-9)

    items: List[Dict[str, Any]] = []
    for idx, fname in enumerate(FEATURE_NAMES):
        col = X[:, idx]
        std = float(np.std(col))
        if std > 1e-7:
            corr = float(np.corrcoef(col, y)[0, 1])
            if np.isnan(corr):
                corr = 0.0
        else:
            corr = 0.0
        items.append(
            {
                "feature": fname,
                "label_vi": FEATURE_LABELS_VI[fname],
                "importance": round(float(raw_imp[idx]), 5),
                "direction_corr": round(corr, 4),
            }
        )
    items.sort(key=lambda r: r["importance"], reverse=True)
    return items


def _safe_stratify(labels: List[str], y: np.ndarray):
    """Fall back to binary y stratification if any rare real-feedback archetype has < 2 samples."""
    counts: Dict[str, int] = {}
    for lbl in labels:
        counts[lbl] = counts.get(lbl, 0) + 1
    if all(c >= 2 for c in counts.values()):
        return labels
    return y


def _evaluate_single_task(
    name: str,
    X: np.ndarray,
    y: np.ndarray,
    sample_weights: np.ndarray,
    stratify_labels: List[str],
    seed: int = 42,
) -> Tuple[VotingClassifier, Dict[str, Any], Dict[str, np.ndarray]]:
    strat = _safe_stratify(stratify_labels, y)
    X_train, X_test, y_train, y_test, w_train, w_test = train_test_split(
        X, y, sample_weights, test_size=0.20, random_state=seed, stratify=strat
    )

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    cv_probs = np.zeros(len(y_train), dtype=np.float32)
    for tr_idx, va_idx in cv.split(X_train, y_train):
        fold_model = _build_ensemble(seed)
        fold_model.fit(X_train[tr_idx], y_train[tr_idx], sample_weight=w_train[tr_idx])
        cv_probs[va_idx] = fold_model.predict_proba(X_train[va_idx])[:, 1]
    cv_preds = (cv_probs >= 0.5).astype(int)

    final_model = _build_ensemble(seed)
    final_model.fit(X_train, y_train, sample_weight=w_train)
    test_probs = final_model.predict_proba(X_test)[:, 1]
    test_preds = (test_probs >= 0.5).astype(int)

    prod_model = _build_ensemble(seed)
    prod_model.fit(X, y, sample_weight=sample_weights)

    top_feats = _extract_feature_importances(prod_model, X, y)
    metrics = {
        "task": name,
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "positive_rate": round(float(np.mean(y)), 4),
        "cv_5fold": {
            "accuracy": round(float(accuracy_score(y_train, cv_preds)), 4),
            "precision": round(float(precision_score(y_train, cv_preds, zero_division=0)), 4),
            "recall": round(float(recall_score(y_train, cv_preds, zero_division=0)), 4),
            "f1": round(float(f1_score(y_train, cv_preds, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y_train, cv_probs)), 4),
        },
        "holdout_test": {
            "accuracy": round(float(accuracy_score(y_test, test_preds)), 4),
            "precision": round(float(precision_score(y_test, test_preds, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, test_preds, zero_division=0)), 4),
            "f1": round(float(f1_score(y_test, test_preds, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y_test, test_probs)), 4),
            "confusion_matrix": confusion_matrix(y_test, test_preds).tolist(),
        },
        "top_features": top_feats[:10],
    }

    imp_map = {r["feature"]: r["importance"] for r in top_feats}
    corr_map = {r["feature"]: r["direction_corr"] for r in top_feats}
    stats = {
        "mean": np.mean(X, axis=0).astype(np.float32),
        "std": np.maximum(np.std(X, axis=0), 1e-4).astype(np.float32),
        "importances": np.array([imp_map[fn] for fn in FEATURE_NAMES], dtype=np.float32),
        "corrs": np.array([corr_map[fn] for fn in FEATURE_NAMES], dtype=np.float32),
    }
    return prod_model, metrics, stats


def _train_category_models(
    X: np.ndarray,
    y_categories: Dict[str, np.ndarray],
    sample_weights: np.ndarray,
    seed: int = 42,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    models: Dict[str, Any] = {}
    metrics: Dict[str, Any] = {}
    for idx, cat_key in enumerate(CATEGORY_KEYS):
        y_cat = y_categories[cat_key]
        if len(np.unique(y_cat)) < 2:
            continue
        X_tr, X_te, y_tr, y_te, w_tr, _ = train_test_split(
            X, y_cat, sample_weights, test_size=0.20, random_state=seed + 10 + idx, stratify=y_cat
        )
        clf = GradientBoostingClassifier(
            n_estimators=120, learning_rate=0.07, max_depth=3, random_state=seed + 10 + idx
        )
        clf.fit(X_tr, y_tr, sample_weight=w_tr)
        probs = clf.predict_proba(X_te)[:, 1]
        preds = (probs >= 0.5).astype(int)

        prod_clf = GradientBoostingClassifier(
            n_estimators=120, learning_rate=0.07, max_depth=3, random_state=seed + 10 + idx
        )
        prod_clf.fit(X, y_cat, sample_weight=sample_weights)
        models[cat_key] = prod_clf
        metrics[cat_key] = {
            "label_vi": CATEGORY_LABELS_VI[cat_key],
            "positive_rate": round(float(np.mean(y_cat)), 4),
            "test_f1": round(float(f1_score(y_te, preds, zero_division=0)), 4),
            "test_roc_auc": round(float(roc_auc_score(y_te, probs)), 4),
        }
    return models, metrics


def train_and_save_models(
    n_samples: int = 1800,
    seed: int = 42,
    extra_jsonl_path: Optional[str] = None,
    feedback_path: Optional[Path] = None,
    include_feedback_store: bool = True,
    artifact_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Train core 3 ensemble classifiers + 4 per-category risk models and persist bundle & metrics."""
    out_dir = Path(artifact_dir) if artifact_dir else DEFAULT_ARTIFACT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    ds = build_training_dataset(
        n_samples=n_samples,
        seed=seed,
        extra_jsonl_path=extra_jsonl_path,
        feedback_path=feedback_path,
        include_feedback_store=include_feedback_store,
    )

    promo_model, promo_metrics, promo_stats = _evaluate_single_task(
        "tiktokshop_promo_recognition", ds.X, ds.y_promo, ds.sample_weights, ds.archetypes, seed=seed
    )
    aigc_model, aigc_metrics, aigc_stats = _evaluate_single_task(
        "aigc_content_detection", ds.X, ds.y_aigc, ds.sample_weights, ds.archetypes, seed=seed + 1
    )
    violation_model, violation_metrics, violation_stats = _evaluate_single_task(
        "policy_violation_risk_prediction", ds.X, ds.y_violation, ds.sample_weights, ds.archetypes, seed=seed + 2
    )
    category_models, category_metrics = _train_category_models(
        ds.X, ds.y_categories, ds.sample_weights, seed=seed
    )

    bundle = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "feature_names": FEATURE_NAMES,
        "real_feedback_samples": ds.real_feedback_count,
        "promo_model": promo_model,
        "aigc_model": aigc_model,
        "violation_model": violation_model,
        "category_models": category_models,
        "stats": {
            "promo": promo_stats,
            "aigc": aigc_stats,
            "violation": violation_stats,
        },
    }

    bundle_path = out_dir / "tiktokshop_guard_bundle.joblib"
    metrics_path = out_dir / "evaluation_metrics.json"
    joblib.dump(bundle, bundle_path)

    report = {
        "model_version": MODEL_VERSION,
        "trained_at": bundle["trained_at"],
        "dataset_total_samples": int(len(ds.X)),
        "real_feedback_samples": int(ds.real_feedback_count),
        "feature_count": len(FEATURE_NAMES),
        "bundle_path": str(bundle_path),
        "tasks": {
            "promo_recognition": promo_metrics,
            "aigc_detection": aigc_metrics,
            "policy_violation_risk": violation_metrics,
        },
        "category_models": category_metrics,
    }
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    return report


def load_or_train_bundle(artifact_dir: Optional[Path] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Load pre-trained model bundle & metrics, or auto-train baseline if missing."""
    out_dir = Path(artifact_dir) if artifact_dir else DEFAULT_ARTIFACT_DIR
    bundle_path = out_dir / "tiktokshop_guard_bundle.joblib"
    metrics_path = out_dir / "evaluation_metrics.json"

    if not bundle_path.exists() or not metrics_path.exists():
        metrics = train_and_save_models(artifact_dir=out_dir)
        bundle = joblib.load(bundle_path)
        return bundle, metrics

    bundle = joblib.load(bundle_path)
    with open(metrics_path, "r", encoding="utf-8") as f:
        metrics = json.load(f)
    return bundle, metrics
