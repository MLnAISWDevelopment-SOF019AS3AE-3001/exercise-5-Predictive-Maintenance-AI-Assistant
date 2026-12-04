import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.config import (
     RAW_DATA_PATH,
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    NUMERICAL_FEATURES,
    CATEGORICAL_FEATURES,
    RANDOM_STATE,
    TRAIN_SIZE,
    VALIDATION_SIZE,
    TEST_SIZE
)


def load_dataset() -> pd.DataFrame:
    """Load and validate the raw predictive maintenance dataset."""

    df = pd.read_csv(RAW_DATA_PATH)

    required_columns = FEATURE_COLUMNS + [TARGET_COLUMN]

    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    return df


def select_features(
    df: pd.DataFrame
) -> tuple[pd.DataFrame, pd.Series]:
    """Separate model input features and target variable."""

    X = df[FEATURE_COLUMNS].copy()
    y = df[TARGET_COLUMN].copy()

    return X, y

def split_dataset(X: pd.DataFrame, y: pd.Series):
    """Create stratified training, validation and test sets."""

    X_train, X_temp, y_train, y_temp = train_test_split(
        X,
        y,
        train_size=TRAIN_SIZE,
        random_state=RANDOM_STATE,
        stratify=y
    )

    relative_test_size = TEST_SIZE / (
        VALIDATION_SIZE + TEST_SIZE
    )

    X_val, X_test, y_val, y_test = train_test_split(
        X_temp,
        y_temp,
        test_size=relative_test_size,
        random_state=RANDOM_STATE,
        stratify=y_temp
    )

    return X_train, X_val, X_test, y_train, y_val, y_test

def build_preprocessor(
    scale_numerical: bool = True
) -> ColumnTransformer:
    """Build the feature preprocessing pipeline."""

    numerical_transformer = (
        StandardScaler()
        if scale_numerical
        else "passthrough"
    )

    categorical_transformer = OneHotEncoder(
        handle_unknown="ignore",
        sparse_output=False
    )

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "numerical",
                numerical_transformer,
                NUMERICAL_FEATURES
            ),
            (
                "categorical",
                categorical_transformer,
                CATEGORICAL_FEATURES
            )
        ],
        remainder="drop"
    )

    return preprocessor