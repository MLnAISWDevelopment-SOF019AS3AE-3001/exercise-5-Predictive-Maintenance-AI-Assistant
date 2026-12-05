
import argparse
import json
from pathlib import Path

import joblib
import sklearn

from sklearn.utils.validation import check_is_fitted

from ml.config import (
    MODEL_DIR,
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    RANDOM_STATE,
)

from ml.preprocessing import (
    load_dataset,
    select_features,
    split_dataset,
)

from ml.evaluation import (
    calculate_metrics,
    calculate_confusion_matrix,
)


def load_selected_model(model_dir):
    model_dir = Path(model_dir)

    metadata = json.loads(
        (model_dir / "metadata.json").read_text()
    )

    if metadata["sklearn_version"] != sklearn.__version__:
        raise ValueError("Scikit-learn version mismatch")

    if metadata["features"] != FEATURE_COLUMNS:
        raise ValueError("Model feature schema mismatch")

    if metadata["target"] != TARGET_COLUMN:
        raise ValueError("Model target mismatch")

    if metadata["random_state"] != RANDOM_STATE:
        raise ValueError("Random state mismatch")

    threshold = metadata["classification_threshold"]

    if threshold is not None and not 0.0 <= threshold <= 1.0:
        raise ValueError("Invalid classification threshold")

    pipeline = joblib.load(model_dir / "model.joblib")

    check_is_fitted(pipeline)

    if list(pipeline.classes_) != [0, 1]:
        raise ValueError("Unexpected classification labels")

    return pipeline, metadata


def evaluate_model(pipeline, X_test, y_test, threshold=None):
    if threshold is not None and not 0.0 <= threshold <= 1.0:
        raise ValueError("Threshold must be between 0 and 1")

    y_proba = pipeline.predict_proba(X_test)[:, 1]

    if threshold is None:
        y_pred = pipeline.predict(X_test)
    else:
        y_pred = (y_proba >= threshold).astype(int)

    metrics = calculate_metrics(
        y_test,
        y_pred,
        y_proba,
    )

    confusion = calculate_confusion_matrix(
        y_test,
        y_pred,
    )

    return metrics, confusion


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate the selected model on holdout data."
    )

    parser.add_argument(
        "--model-dir",
        type=Path,
        default=MODEL_DIR / "selected",
        help="Directory containing trusted model artifacts",
    )

    args = parser.parse_args()

    pipeline, metadata = load_selected_model(
        args.model_dir
    )

    df = load_dataset()
    X, y = select_features(df)

    _, _, X_test, _, _, y_test = split_dataset(X, y)

    threshold = metadata["classification_threshold"]

    metrics, confusion = evaluate_model(
        pipeline,
        X_test,
        y_test,
        threshold=threshold,
    )

    print("Final holdout test evaluation")
    print("=" * 40)

    print(f"Model: {metadata['model_name']}")
    print(f"Classification threshold: {threshold}")
    print(f"Test samples: {len(X_test)}")
    print(f"Actual failures: {int(y_test.sum())}")

    print("\nTest metrics:")

    for name, value in metrics.items():
        print(f"{name}: {value:.4f}")

    print("\nConfusion matrix:")

    for name, value in confusion.items():
        print(f"{name}: {value}")


if __name__ == "__main__":
    main()
