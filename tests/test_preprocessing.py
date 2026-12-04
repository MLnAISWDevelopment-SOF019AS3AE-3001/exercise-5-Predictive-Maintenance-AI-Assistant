import numpy as np
import pytest

from ml.config import FEATURE_COLUMNS, TARGET_COLUMN

from ml.preprocessing import (
    load_dataset,
    select_features,
    split_dataset,
    build_preprocessor
)


@pytest.fixture(scope="module")
def dataset():
    return load_dataset()


@pytest.fixture(scope="module")
def splits(dataset):
    X, y = select_features(dataset)
    return split_dataset(X, y)

def test_dataset_shape(dataset):
    assert dataset.shape == (10000, 14)


def test_missing_values(dataset):
    assert dataset.isnull().sum().sum() == 0


def test_feature_selection(dataset):
    X, y = select_features(dataset)

    assert X.shape == (10000, 6)
    assert y.shape == (10000,)
    assert X.columns.tolist() == FEATURE_COLUMNS
    assert y.name == TARGET_COLUMN


def test_target_values(dataset):
    _, y = select_features(dataset)

    assert set(y.unique()) == {0, 1}

def test_split_sizes(splits):
    X_train, X_val, X_test, y_train, y_val, y_test = splits

    assert len(X_train) == len(y_train) == 7000
    assert len(X_val) == len(y_val) == 1500
    assert len(X_test) == len(y_test) == 1500


def test_no_data_overlap(splits):
    X_train, X_val, X_test, *_ = splits

    assert not set(X_train.index) & set(X_val.index)
    assert not set(X_train.index) & set(X_test.index)
    assert not set(X_val.index) & set(X_test.index)


def test_stratification(splits):
    _, _, _, y_train, y_val, y_test = splits

    expected_rate = 0.0339

    for y in [y_train, y_val, y_test]:
        assert abs(y.mean() - expected_rate) < 0.001

def test_preprocessor_output_shape(splits):
    X_train, X_val, X_test, *_ = splits

    preprocessor = build_preprocessor()

    assert preprocessor.fit_transform(X_train).shape == (7000, 8)
    assert preprocessor.transform(X_val).shape == (1500, 8)
    assert preprocessor.transform(X_test).shape == (1500, 8)


def test_numerical_scaling(splits):
    X_train, *_ = splits

    preprocessor = build_preprocessor()
    transformed = preprocessor.fit_transform(X_train)

    numerical = transformed[:, :5]

    assert np.allclose(numerical.mean(axis=0), 0)
    assert np.allclose(numerical.std(axis=0), 1)


def test_one_hot_encoding(splits):
    X_train, *_ = splits

    preprocessor = build_preprocessor()
    transformed = preprocessor.fit_transform(X_train)

    categorical = transformed[:, 5:]

    assert np.isin(categorical, [0, 1]).all()
    assert np.allclose(categorical.sum(axis=1), 1)


def test_without_scaling(splits):
    X_train, *_ = splits

    preprocessor = build_preprocessor(scale_numerical=False)
    transformed = preprocessor.fit_transform(X_train)

    original = X_train[FEATURE_COLUMNS[1:]].to_numpy()

    assert np.allclose(transformed[:, :5], original)