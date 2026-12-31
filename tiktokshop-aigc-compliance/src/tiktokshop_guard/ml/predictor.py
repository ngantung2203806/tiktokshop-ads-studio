"""Inference and feature-attribution driver computation for trained ML ensemble models."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from ..schemas import FeatureDriver, MLPrediction
from .features import FEATURE_LABELS_VI, FEATURE_NAMES, feature_dict_to_array
from .trainer import load_or_train_bundle

_BUNDLE_CACHE: Optional[Dict[str, Any]] = None
_METRICS_CACHE: Optional[Dict[str, Any]] = None


def get_cached_bundle(artifact_dir: Optional[Path] = None, force_reload: bool = False):
    global _BUNDLE_CACHE, _METRICS_CACHE
    if force_reload or _BUNDLE_CACHE is None or artifact_dir is not None:
        bundle, metrics = load_or_train_bundle(artifact_dir=artifact_dir)
        if artifact_dir is None:
            _BUNDLE_CACHE = bundle
            _METRICS_CACHE = metrics
        return bundle, metrics
    return _BUNDLE_CACHE, _METRICS_CACHE


def _compute_local_drivers(
    x_vec: np.ndarray,
    stats: Dict[str, np.ndarray],
    top_k: int = 5,
) -> List[FeatureDriver]:
    mean = stats["mean"]
    std = stats["std"]
    importances = stats["importances"]
    corrs = stats["corrs"]

    z = (x_vec - mean) / std
    signed_impact = z * importances * np.sign(corrs)
    order = np.argsort(np.abs(signed_impact))[::-1][:top_k]

    drivers: List[FeatureDriver] = []
    for idx in order:
        fname = FEATURE_NAMES[int(idx)]
        imp = float(signed_impact[int(idx)])
        if imp > 0.015:
            direction = "increases_risk"
        elif imp < -0.015:
            direction = "reduces_risk"
        else:
            direction = "neutral"
        drivers.append(
            FeatureDriver(
                feature_name=fname,
                label_vi=FEATURE_LABELS_VI[fname],
                value=round(float(x_vec[int(idx)]), 4),
                contribution=round(imp, 4),
                direction=direction,
            )
        )
    return drivers


def predict_from_features(
    feature_dict: Dict[str, float],
    artifact_dir: Optional[Path] = None,
) -> MLPrediction:
    """Predict TikTok Shop promo, AIGC presence, and policy violation probability."""
    bundle, _ = get_cached_bundle(artifact_dir=artifact_dir)
    x_vec = feature_dict_to_array(feature_dict)
    X = x_vec.reshape(1, -1)

    promo_prob = float(bundle["promo_model"].predict_proba(X)[0, 1])
    aigc_prob = float(bundle["aigc_model"].predict_proba(X)[0, 1])
    viol_prob = float(bundle["violation_model"].predict_proba(X)[0, 1])

    category_probs: Dict[str, float] = {}
    for cat_key, clf in (bundle.get("category_models") or {}).items():
        try:
            category_probs[cat_key] = round(float(clf.predict_proba(X)[0, 1]), 4)
        except Exception:
            continue

    promo_drivers = _compute_local_drivers(x_vec, bundle["stats"]["promo"], top_k=5)
    viol_drivers = _compute_local_drivers(x_vec, bundle["stats"]["violation"], top_k=6)

    return MLPrediction(
        is_tiktokshop_promo=promo_prob >= 0.50,
        tiktokshop_promo_prob=round(promo_prob, 4),
        aigc_detected=aigc_prob >= 0.50,
        aigc_probability=round(aigc_prob, 4),
        policy_violation_prob=round(viol_prob, 4),
        category_risk_probs=category_probs,
        model_version=str(bundle.get("model_version", "unknown")),
        top_promo_drivers=promo_drivers,
        top_violation_drivers=viol_drivers,
    )
