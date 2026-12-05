
from kfp import dsl
from kfp.aws import use_aws_secret
from pipelines.train_component import train_component


@dsl.pipeline(
    name="predictive-maintenance-training",
    description="Train and evaluate predictive maintenance models.",
)
def predictive_maintenance_pipeline(
    training_image: str = "ghcr.io/samir-bk/predictive-maintenance-training:v4-amd64",
    model_name: str = "logistic_regression",
    mlflow_tracking_uri: str = "http://mlflow.mlflow.svc.cluster.local:5000",
    mlflow_s3_endpoint_url: str = "http://mlflow-minio-service.mlflow.svc.cluster.local:9000",
    threshold: float = 0.5,
):
    training_task = train_component(
        training_image=training_image,
        model_name=model_name,
        mlflow_tracking_uri=mlflow_tracking_uri,
        mlflow_s3_endpoint_url=mlflow_s3_endpoint_url,
        log_artifacts=True,
        threshold=threshold,
    )

    training_task.apply(
        use_aws_secret(secret_name="aws-secret")
    )

    training_task.execution_options.caching_strategy.max_cache_staleness = "P0D"
