import os

import mlflow

EXPERIMENT_NAME = "exercise-5-predictive-maintenance"


def configure_mlflow():
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI")

    if not tracking_uri:
        raise ValueError("MLFLOW_TRACKING_URI is not configured.")

    mlflow.set_tracking_uri(tracking_uri)

    experiment = mlflow.get_experiment_by_name(EXPERIMENT_NAME)

    if experiment is None:
        raise ValueError(f"Experiment '{EXPERIMENT_NAME}' not found.")

    mlflow.set_experiment(experiment_id=experiment.experiment_id)

    return experiment