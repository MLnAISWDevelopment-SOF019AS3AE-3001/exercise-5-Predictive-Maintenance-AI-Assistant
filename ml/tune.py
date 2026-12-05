
from sklearn.model_selection import GridSearchCV, StratifiedKFold

from ml.config import RANDOM_STATE
from ml.train import build_models, build_pipeline
from ml.preprocessing import (
    load_dataset,
    select_features,
    split_dataset,
)
from ml.evaluation import (
    calculate_metrics,
    calculate_confusion_matrix,
)


def build_parameter_grid():
    return {
        "classifier__n_estimators": [100, 200, 300],
        "classifier__learning_rate": [0.05, 0.1],
        "classifier__max_depth": [2, 3, 4],
    }


def tune_gradient_boosting(X_train, y_train):
    model = build_models()["gradient_boosting"]

    pipeline = build_pipeline(
        model,
        scale_numerical=False,
    )

    cv = StratifiedKFold(
        n_splits=3,
        shuffle=True,
        random_state=RANDOM_STATE,
    )

    search = GridSearchCV(
        estimator=pipeline,
        param_grid=build_parameter_grid(),
        scoring="average_precision",
        cv=cv,
        n_jobs=2,
        verbose=2,
        refit=True,
        error_score="raise",
    )

    search.fit(X_train, y_train)

    return search


def main():
    df = load_dataset()
    X, y = select_features(df)

    X_train, X_val, _, y_train, y_val, _ = split_dataset(X, y)

    search = tune_gradient_boosting(X_train, y_train)

    print("\nBest hyperparameters:")

    for name, value in search.best_params_.items():
        print(f"{name}: {value}")

    print(
        f"\nBest CV average precision: "
        f"{search.best_score_:.4f}"
    )

    best_pipeline = search.best_estimator_

    y_proba = best_pipeline.predict_proba(X_val)[:, 1]
    y_pred = best_pipeline.predict(X_val)

    metrics = calculate_metrics(
        y_val, y_pred, y_proba
    )

    confusion = calculate_confusion_matrix(
        y_val, y_pred
    )

    print("\nValidation metrics:")

    for name, value in metrics.items():
        print(f"{name}: {value:.4f}")

    print("\nConfusion matrix:")

    for name, value in confusion.items():
        print(f"{name}: {value}")


if __name__ == "__main__":
    main()
