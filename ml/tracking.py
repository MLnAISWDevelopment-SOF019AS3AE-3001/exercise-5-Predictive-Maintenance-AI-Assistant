import os
from tempfile import TemporaryDirectory

import mlflow

from ml.artifacts import save_model_artifacts


EXPERIMENT_NAME = "exercise-5-predictive-maintenance"


def configure_mlflow():
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI")

    if not tracking_uri:
        raise ValueError("MLFLOW_TRACKING_URI is not configured.")

    mlflow.set_tracking_uri(tracking_uri)

    experiment = mlflow.get_experiment_by_name(EXPERIMENT_NAME)

    if experiment is None:
        raise ValueError(f"Experiment '{EXPERIMENT_NAME}' not found.")

    mlflow.set_experiment(
        experiment_id=experiment.experiment_id
    )

    return experiment


def log_experiment(
    model_name,
    pipeline,
    metrics,
    confusion,
    train_size,
    validation_size,
    log_artifacts=False,
    threshold=None,
):
    classifier = pipeline.named_steps["classifier"]

    with mlflow.start_run(run_name=model_name) as run:

        mlflow.log_param("model_name", model_name)
        mlflow.log_param("train_size", train_size)
        mlflow.log_param("validation_size", validation_size)
        mlflow.log_param(
            "classification_threshold",
            threshold if threshold is not None else "default",
        )

        mlflow.log_params(classifier.get_params())

        mlflow.log_metrics(metrics)
        mlflow.log_metrics(confusion)

        if log_artifacts:
            with TemporaryDirectory() as directory:
                model_path, metadata_path = save_model_artifacts(
                    pipeline=pipeline,
                    model_name=model_name,
                    metrics=metrics,
                    output_dir=directory,
                    threshold=threshold,
                )

                mlflow.log_artifact(
                    str(model_path),
                    artifact_path="model",
                )

                mlflow.log_artifact(
                    str(metadata_path),
                    artifact_path="model",
                )

        run_id = run.info.run_id

    return run_id