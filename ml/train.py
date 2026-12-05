from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.pipeline import Pipeline
import argparse

from ml.tracking import (
    configure_mlflow,
    log_experiment
)

from ml.config import RANDOM_STATE

from ml.preprocessing import (
    load_dataset,
    select_features,
    split_dataset,
    build_preprocessor,
)

from ml.evaluation import (
    calculate_metrics,
    calculate_confusion_matrix,
)

def build_models():
    return {
        "dummy_classifier": DummyClassifier(
            strategy="most_frequent"
        ),
        "logistic_regression": LogisticRegression(
            max_iter=1000,
            random_state=RANDOM_STATE
        ),
        "logistic_regression_balanced": LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=RANDOM_STATE
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=100,
            random_state=RANDOM_STATE,
            n_jobs=1,
        ),
        "random_forest_balanced": RandomForestClassifier(
            n_estimators=100,
            class_weight="balanced",
            random_state=RANDOM_STATE,
            n_jobs=1,
        ),
        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=3,
            random_state=RANDOM_STATE,
        ),
        "gradient_boosting_optimized": GradientBoostingClassifier(
            n_estimators=300,
            learning_rate=0.05,
            max_depth=3,
            random_state=RANDOM_STATE,
        ),
    }

def build_pipeline(model, scale_numerical=True):
    return Pipeline(
        steps=[
            (
                "preprocessor",
                build_preprocessor(
                    scale_numerical=scale_numerical
                )
            ),
            ("classifier", model),
        ]
    )


def train_model(
    pipeline,
    X_train,
    y_train,
    X_val,
    y_val,
    threshold=None,
):
    if threshold is not None and not 0.0 <= threshold <= 1.0:
        raise ValueError("Threshold must be between 0 and 1")

    pipeline.fit(X_train, y_train)

    y_proba = pipeline.predict_proba(X_val)[:, 1]

    if threshold is None:
        y_pred = pipeline.predict(X_val)
    else:
        y_pred = (y_proba >= threshold).astype(int)

    metrics = calculate_metrics(
        y_val, y_pred, y_proba
    )

    confusion = calculate_confusion_matrix(
        y_val, y_pred
    )

    return pipeline, metrics, confusion


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--log-mlflow",
        action="store_true",
        help="Log experiments to the MLflow server",
    )

    parser.add_argument(
        "--model",
        choices=list(build_models().keys()),
        default=None,
        help="Train a specific model",
    )

    parser.add_argument(
        "--log-artifacts",
        action="store_true",
        help="Save trained model artifacts to MLflow",
    )

    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Custom classification threshold between 0 and 1",
    )
    args = parser.parse_args()

    if args.threshold is not None and not 0.0 <= args.threshold <= 1.0:
        parser.error("--threshold must be between 0 and 1")

    if args.log_artifacts and not args.log_mlflow:
        parser.error("--log-artifacts requires --log-mlflow")

    if args.log_mlflow:
        configure_mlflow()

    df = load_dataset()
    X, y = select_features(df)

    (
        X_train,
        X_val,
        X_test,
        y_train,
        y_val,
        y_test,
    ) = split_dataset(X, y)

    models = build_models()

    if args.model:
        models = {
            args.model: models[args.model]
        }

    for name, model in models.items():
        scale_numerical = not isinstance(
            model, 
            (
                RandomForestClassifier, GradientBoostingClassifier,
            ),
        )
        pipeline = build_pipeline(
            model, scale_numerical=scale_numerical,
        )

        pipeline, metrics, confusion = train_model(
            pipeline,
            X_train,
            y_train,
            X_val,
            y_val,
            threshold=args.threshold,
        )

        print(f"\nModel: {name}")

        print(
            f"Classification threshold: "
            f"{args.threshold if args.threshold is not None else 'default'}"
        )
        print("\nMetrics:")
        for metric, value in metrics.items():
            print(f"{metric}: {value:.4f}")

        print("\nConfusion Matrix:")
        for key, value in confusion.items():
            print(f"{key}: {value}")

        if args.log_mlflow:
            run_id = log_experiment(
                model_name=name,
                pipeline=pipeline,
                metrics=metrics,
                confusion=confusion,
                train_size=len(X_train),
                validation_size=len(X_val),
                log_artifacts=args.log_artifacts,
                threshold=args.threshold,
            )

            print(f"\nMLflow Run ID: {run_id}")

        print("-" * 50)


if __name__ == "__main__":
    main()