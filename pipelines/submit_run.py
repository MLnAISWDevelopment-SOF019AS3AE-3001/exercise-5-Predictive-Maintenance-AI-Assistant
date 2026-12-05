
import argparse

import kfp

from pipelines.pipeline_definition import (
    predictive_maintenance_pipeline,
)


KFP_ENDPOINT = "http://127.0.0.1:8081"
EXPERIMENT_NAME = "exercise-5-predictive-maintenance"

SUPPORTED_MODELS = [
    "dummy_classifier",
    "logistic_regression",
    "logistic_regression_balanced",
    "random_forest",
    "random_forest_balanced",
    "gradient_boosting",
    "gradient_boosting_optimized",
]


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--model",
        choices=SUPPORTED_MODELS,
        default="logistic_regression",
    )

    parser.add_argument(
        "--threshold",
        type=float,
        default=0.5,
        help="Classification threshold between 0 and 1",
    )

    parser.add_argument(
        "--endpoint",
        default=KFP_ENDPOINT,
    )

    parser.add_argument(
        "--submit",
        action="store_true",
        help="Submit the pipeline to Kubeflow",
    )

    parser.add_argument(
        "--namespace",
        default=None,
        help="Authorized Kubeflow execution namespace",
    )

    args = parser.parse_args()

    if args.submit and not args.namespace:
        parser.error("--submit requires --namespace")

    if not 0.0 <= args.threshold <= 1.0:
        parser.error("--threshold must be between 0 and 1")

    run_name = (
        f"predictive-maintenance-{args.model}"
        f"-threshold-{args.threshold}"
    )

    arguments = {
        "model_name": args.model,
        "threshold": args.threshold,
    }

    print(f"Kubeflow endpoint: {args.endpoint}")
    print(f"Experiment: {EXPERIMENT_NAME}")
    print(f"Run name: {run_name}")
    print(f"Arguments: {arguments}")
    print(f"Namespace: {args.namespace}")

    if not args.submit:
        print("Dry run: no pipeline submitted.")
        return

    client = kfp.Client(host=args.endpoint)

    run = client.create_run_from_pipeline_func(
        pipeline_func=predictive_maintenance_pipeline,
        arguments=arguments,
        run_name=run_name,
        experiment_name=EXPERIMENT_NAME,
        enable_caching=False,
        namespace=args.namespace,
    )

    print(f"Pipeline run ID: {run.run_id}")


if __name__ == "__main__":
    main()
