import pytest

from ml.evaluation import (
    calculate_metrics,
    calculate_confusion_matrix,
)

def test_calculate_metrics():
    y_true = [0, 1, 1, 0]
    y_pred = [0, 1, 0, 0]
    y_proba = [0.1, 0.9, 0.4, 0.2]

    metrics = calculate_metrics(y_true, y_pred, y_proba)

    assert metrics["accuracy"] == pytest.approx(0.75)
    assert metrics["precision"] == pytest.approx(1.0)
    assert metrics["recall"] == pytest.approx(0.5)
    assert metrics["f1"] == pytest.approx(2 / 3)
    assert metrics["roc_auc"] == pytest.approx(1.0)
    assert metrics["average_precision"] == pytest.approx(1.0)

def test_perfect_predictions():
    y_true = [0, 1, 1, 0]
    y_pred = [0, 1, 1, 0]
    y_proba = [0.1, 0.9, 0.8, 0.2]

    metrics = calculate_metrics(y_true, y_pred, y_proba)

    for value in metrics.values():
        assert value == pytest.approx(1.0)

def test_no_failure_predictions():
    y_true = [0, 0, 0, 1]
    y_pred = [0, 0, 0, 0]
    y_proba = [0.0, 0.0, 0.0, 0.0]

    metrics = calculate_metrics(y_true, y_pred, y_proba)

    assert metrics["accuracy"] == pytest.approx(0.75)
    assert metrics["precision"] == 0.0
    assert metrics["recall"] == 0.0
    assert metrics["f1"] == 0.0
    assert metrics["roc_auc"] == pytest.approx(0.5)
    assert metrics["average_precision"] == pytest.approx(0.25)

def test_calculate_confusion_matrix():
    y_true = [0, 1, 1, 0]
    y_pred = [0, 1, 0, 0]

    result = calculate_confusion_matrix(y_true, y_pred)

    assert result == {
        "true_negatives": 2,
        "false_positives": 0,
        "false_negatives": 1,
        "true_positives": 1,
    }

def test_confusion_matrix_single_class():
    y_true = [0, 0, 0]
    y_pred = [0, 0, 0]

    result = calculate_confusion_matrix(y_true, y_pred)

    assert result == {
        "true_negatives": 3,
        "false_positives": 0,
        "false_negatives": 0,
        "true_positives": 0,
    }