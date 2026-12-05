import json
from pathlib import Path

import joblib
import sklearn

from ml.config import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    RANDOM_STATE,
)


def save_model_artifacts(
    pipeline,
    model_name,
    metrics,
    output_dir,
    threshold=None,
):
    if threshold is not None and not 0.0 <= threshold <= 1.0:
        raise ValueError("Threshold must be between 0 and 1")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    model_path = output_dir / "model.joblib"
    metadata_path = output_dir / "metadata.json"

    joblib.dump(pipeline, model_path)

    metadata = {
        "model_name": model_name,
        "features": FEATURE_COLUMNS,
        "target": TARGET_COLUMN,
        "random_state": RANDOM_STATE,
        "sklearn_version": sklearn.__version__,
        "classification_threshold": threshold,
        "metrics": metrics,
    }

    with metadata_path.open("w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=4)

    return model_path, metadata_path