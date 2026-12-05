
from kfp import dsl
from kubernetes.client import V1EnvVar


def train_component(
    training_image,
    model_name,
    mlflow_tracking_uri,
    mlflow_s3_endpoint_url,
    log_artifacts=False,
    threshold=None,
):
    arguments = [
        "--model", model_name,
        "--log-mlflow",
    ]

    if log_artifacts:
        arguments.append("--log-artifacts")

    if threshold is not None:
        arguments.extend(["--threshold", threshold])

    return dsl.ContainerOp(
        name="train-predictive-maintenance",
        image=training_image,
        command=["python", "-m", "ml.train"],
        arguments=arguments,
    ).add_env_variable(
        V1EnvVar(
            name="MLFLOW_TRACKING_URI",
            value=mlflow_tracking_uri,
        )
    ).add_env_variable(
        V1EnvVar(
            name="MLFLOW_S3_ENDPOINT_URL",
            value=mlflow_s3_endpoint_url,
        )
    )
