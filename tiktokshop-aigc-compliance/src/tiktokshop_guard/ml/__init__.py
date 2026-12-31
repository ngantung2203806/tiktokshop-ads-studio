"""Machine Learning feature engineering, dataset synthesis, adaptive training, and inference."""

from .features import FEATURE_NAMES, FEATURE_LABELS_VI, FEATURE_SPECS, build_feature_dict, feature_dict_to_array
from .dataset import CATEGORY_KEYS, CATEGORY_LABELS_VI, TrainingDataset, build_training_dataset, generate_calibrated_dataset
from .trainer import ScaledLogisticClassifier, train_and_save_models, load_or_train_bundle
from .predictor import predict_from_features, get_cached_bundle

__all__ = [
    "FEATURE_NAMES",
    "FEATURE_LABELS_VI",
    "FEATURE_SPECS",
    "CATEGORY_KEYS",
    "CATEGORY_LABELS_VI",
    "TrainingDataset",
    "build_feature_dict",
    "feature_dict_to_array",
    "build_training_dataset",
    "generate_calibrated_dataset",
    "ScaledLogisticClassifier",
    "train_and_save_models",
    "load_or_train_bundle",
    "predict_from_features",
    "get_cached_bundle",
]
