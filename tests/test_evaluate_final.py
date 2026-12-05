
import json
from unittest.mock import Mock

import joblib
import numpy as np
import pandas as pd
import pytest
import sklearn

from sklearn.linear_model import LogisticRegression

from ml.config import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    RANDOM_STATE,
)

from ml.train import build_pipeline

from ml.evaluate_final import (
    load_selected_model,
    evaluate_model,
)


@pytest.fixture
def prediction_data():
    pipeline = Mock()

    pipeline.predict_proba.return_value = np.array([
        [0.90, 0.10],
        [0.75, 0.25],
        [0.60, 0.40],
        [0.10, 0.90],
    ])

    pipeline.predict.return_value = np.array([
        0, 0, 0, 1
    ])

    X = np.zeros((4, 6))
    y = np.array([0, 1, 1, 1])

    return pipeline, X, y


def test_default_prediction(prediction_data):
    pipeline, X, y = prediction_data

    metrics, confusion = evaluate_model(
        pipeline, X, y
    )

    pipeline.predict.assert_called_once_with(X)

    assert confusion["true_positives"] == 1
    assert confusion["false_negatives"] == 2
    assert metrics["accuracy"] == pytest.approx(0.5)


def test_custom_threshold(prediction_data):
    pipeline, X, y = prediction_data

    metrics, confusion = evaluate_model(
        pipeline, X, y, threshold=0.25
    )

    pipeline.predict.assert_not_called()

    assert confusion["true_positives"] == 3
    assert confusion["true_negatives"] == 1
    assert confusion["false_positives"] == 0
    assert confusion["false_negatives"] == 0


def test_threshold_boundary(prediction_data):
    pipeline, X, y = prediction_data

    _, confusion = evaluate_model(
        pipeline, X, y, threshold=0.25
    )

    assert confusion["true_positives"] == 3

    _, confusion = evaluate_model(
        pipeline, X, y, threshold=0.250001
    )

    assert confusion["true_positives"] == 2
    assert confusion["false_negatives"] == 1


@pytest.mark.parametrize(
    "threshold",
    [-0.1, 1.5, float("nan")],
)
def test_invalid_threshold(prediction_data, threshold):
    pipeline, X, y = prediction_data

    with pytest.raises(ValueError):
        evaluate_model(
            pipeline, X, y, threshold=threshold
        )

    pipeline.predict_proba.assert_not_called()


def test_perfect_prediction_metrics(prediction_data):
    pipeline, X, y = prediction_data

    metrics, _ = evaluate_model(
        pipeline, X, y, threshold=0.25
    )

    for name in [
        "accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "average_precision",
    ]:
        assert metrics[name] == pytest.approx(1.0)


@pytest.fixture
def saved_model(tmp_path):
    X = pd.DataFrame(
        [
            ["L", 298, 308, 1500, 30, 20],
            ["M", 299, 309, 1600, 35, 40],
            ["H", 303, 313, 1200, 65, 220],
            ["L", 304, 313, 1250, 70, 240],
        ],
        columns=FEATURE_COLUMNS,
    )

    y = np.array([0, 0, 1, 1])

    pipeline = build_pipeline(
        LogisticRegression(
            max_iter=1000,
            random_state=RANDOM_STATE,
        )
    )

    pipeline.fit(X, y)

    joblib.dump(
        pipeline,
        tmp_path / "model.joblib",
    )

    metadata = {
        "model_name": "test_model",
        "features": FEATURE_COLUMNS,
        "target": TARGET_COLUMN,
        "random_state": RANDOM_STATE,
        "sklearn_version": sklearn.__version__,
        "classification_threshold": 0.25,
    }

    (tmp_path / "metadata.json").write_text(
        json.dumps(metadata)
    )

    return tmp_path, pipeline, X, metadata


def test_load_selected_model(saved_model):
    model_dir, original, X, metadata = saved_model

    loaded, loaded_metadata = load_selected_model(
        model_dir
    )

    assert loaded_metadata == metadata

    np.testing.assert_allclose(
        original.predict_proba(X),
        loaded.predict_proba(X),
    )


@pytest.mark.parametrize(
    "key, value",
    [
        ("sklearn_version", "0.0.0"),
        ("features", ["invalid_feature"]),
        ("target", "invalid_target"),
        ("random_state", -1),
        ("classification_threshold", 1.5),
        ("classification_threshold", -0.1),
        ("classification_threshold", float("nan")),
    ],
)
def test_invalid_metadata(saved_model, key, value):
    model_dir, _, _, metadata = saved_model

    metadata[key] = value

    (model_dir / "metadata.json").write_text(
        json.dumps(metadata)
    )

    with pytest.raises(ValueError):
        load_selected_model(model_dir)
