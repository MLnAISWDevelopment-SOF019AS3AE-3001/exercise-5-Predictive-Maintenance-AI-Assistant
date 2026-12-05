import json

import joblib
import numpy as np
import pytest
import sklearn

from ml.artifacts import save_model_artifacts
from ml.config import FEATURE_COLUMNS, TARGET_COLUMN
from ml.preprocessing import (
    load_dataset,
    select_features,
    split_dataset,
)
from ml.train import (
    build_models,
    build_pipeline,
    train_model,
)


@pytest.fixture(scope="module")
def trained_model():
    X, y = select_features(load_dataset())

    X_train, X_val, _, y_train, y_val, _ = split_dataset(X, y)

    model = build_models()["logistic_regression"]
    pipeline = build_pipeline(model)

    pipeline, metrics, _ = train_model(
        pipeline, X_train, y_train, X_val, y_val
    )

    return pipeline, metrics, X_val


@pytest.fixture
def artifacts(trained_model, tmp_path):
    pipeline, metrics, _ = trained_model

    return save_model_artifacts(
        pipeline=pipeline,
        model_name="logistic_regression",
        metrics=metrics,
        output_dir=tmp_path,
    )


def test_model_artifact_exists(artifacts):
    model_path, _ = artifacts

    assert model_path.exists()
    assert model_path.stat().st_size > 0
    


def test_metadata_artifact_exists(artifacts):
    _, metadata_path = artifacts

    assert metadata_path.exists()
    


def test_model_predictions(trained_model, artifacts):
    pipeline, _, X_val = trained_model
    model_path, _ = artifacts

    loaded_model = joblib.load(model_path)

    np.testing.assert_array_equal(
        pipeline.predict(X_val),
        loaded_model.predict(X_val),
    )


def test_model_probabilities(trained_model, artifacts):
    pipeline, _, X_val = trained_model
    model_path, _ = artifacts

    loaded_model = joblib.load(model_path)

    np.testing.assert_allclose(
        pipeline.predict_proba(X_val),
        loaded_model.predict_proba(X_val),
    )


def test_model_metadata(trained_model, artifacts):
    _, metrics, _ = trained_model
    _, metadata_path = artifacts

    metadata = json.loads(metadata_path.read_text())

    assert metadata["model_name"] == "logistic_regression"
    assert metadata["features"] == FEATURE_COLUMNS
    assert metadata["target"] == TARGET_COLUMN
    assert metadata["sklearn_version"] == sklearn.__version__
    assert metadata["metrics"] == metrics
    assert metadata["classification_threshold"] is None


def test_custom_threshold_metadata(trained_model, tmp_path):
    pipeline, metrics, _ = trained_model

    _, metadata_path = save_model_artifacts(
        pipeline=pipeline,
        model_name="logistic_regression",
        metrics=metrics,
        output_dir=tmp_path,
        threshold=0.25,
    )

    metadata = json.loads(metadata_path.read_text())

    assert metadata["classification_threshold"] == 0.25


def test_threshold_predictions_preserved(trained_model, tmp_path):
    pipeline, metrics, X_val = trained_model

    model_path, metadata_path = save_model_artifacts(
        pipeline=pipeline,
        model_name="logistic_regression",
        metrics=metrics,
        output_dir=tmp_path,
        threshold=0.25,
    )

    loaded_model = joblib.load(model_path)
    metadata = json.loads(metadata_path.read_text())

    original_predictions = (
        pipeline.predict_proba(X_val)[:, 1] >= 0.25
    ).astype(int)

    loaded_predictions = (
        loaded_model.predict_proba(X_val)[:, 1]
        >= metadata["classification_threshold"]
    ).astype(int)

    np.testing.assert_array_equal(
        original_predictions,
        loaded_predictions,
    )


@pytest.mark.parametrize("threshold", [-0.1, 1.5, float("nan")])
def test_invalid_artifact_threshold(
    trained_model, tmp_path, threshold
):
    pipeline, metrics, _ = trained_model

    with pytest.raises(
        ValueError,
        match="Threshold must be between 0 and 1",
    ):
        save_model_artifacts(
            pipeline=pipeline,
            model_name="logistic_regression",
            metrics=metrics,
            output_dir=tmp_path,
            threshold=threshold,
        )
