
import json
from unittest.mock import Mock, patch

import numpy as np
import pytest

from ml.config import FEATURE_COLUMNS
from ml.inference import MachineFailurePredictor


MACHINE_DATA = {
    "machine_type": "L",
    "air_temperature": 300.5,
    "process_temperature": 310.2,
    "rotational_speed": 1500,
    "torque": 45.5,
    "tool_wear": 120,
}


@pytest.fixture
def predictor_factory():

    def create_predictor(probability=0.30, threshold=0.25):

        pipeline = Mock()

        pipeline.predict_proba.return_value = np.array(
            [[1 - probability, probability]]
        )

        pipeline.predict.return_value = np.array([0])

        metadata = {
            "model_name": "gradient_boosting_optimized",
            "classification_threshold": threshold,
        }

        with patch(
            "ml.inference.load_selected_model",
            return_value=(pipeline, metadata),
        ) as loader:

            predictor = MachineFailurePredictor()

        return predictor, pipeline, loader

    return create_predictor


@pytest.mark.parametrize(
    "probability, expected",
    [
        (0.10, 0),
        (0.249999, 0),
        (0.25, 1),
        (0.250001, 1),
        (0.90, 1),
    ],
)
def test_classification_threshold(
    predictor_factory, probability, expected
):

    predictor, _, _ = predictor_factory(probability)

    result = predictor.predict(**MACHINE_DATA)

    assert result["prediction"] == expected
    assert result["failure_probability"] == pytest.approx(
        probability
    )
    assert result["classification_threshold"] == 0.25


def test_default_threshold(predictor_factory):

    predictor, pipeline, _ = predictor_factory(
        probability=0.30,
        threshold=None,
    )

    result = predictor.predict(**MACHINE_DATA)

    assert result["prediction"] == 0
    assert result["classification_threshold"] is None

    pipeline.predict.assert_called_once()


def test_feature_mapping(predictor_factory):

    predictor, pipeline, _ = predictor_factory()

    predictor.predict(**MACHINE_DATA)

    input_df = pipeline.predict_proba.call_args.args[0]

    assert list(input_df.columns) == FEATURE_COLUMNS
    assert input_df.shape == (1, 6)

    assert input_df.iloc[0].to_dict() == {
        "Type": "L",
        "Air temperature": 300.5,
        "Process temperature": 310.2,
        "Rotational speed": 1500,
        "Torque": 45.5,
        "Tool wear": 120,
    }


def test_response_structure(predictor_factory):

    predictor, _, _ = predictor_factory()

    result = predictor.predict(**MACHINE_DATA)

    assert set(result.keys()) == {
        "prediction",
        "failure_probability",
        "classification_threshold",
        "model_name",
    }

    assert result["model_name"] == (
        "gradient_boosting_optimized"
    )

    assert isinstance(result["prediction"], int)
    assert isinstance(result["failure_probability"], float)


def test_model_loaded_once(predictor_factory):

    predictor, pipeline, loader = predictor_factory()

    predictor.predict(**MACHINE_DATA)
    predictor.predict(**MACHINE_DATA)
    predictor.predict(**MACHINE_DATA)

    loader.assert_called_once()

    assert pipeline.predict_proba.call_count == 3


def test_json_serialization(predictor_factory):

    predictor, _, _ = predictor_factory()

    result = predictor.predict(**MACHINE_DATA)

    serialized = json.dumps(result)

    assert json.loads(serialized) == result
