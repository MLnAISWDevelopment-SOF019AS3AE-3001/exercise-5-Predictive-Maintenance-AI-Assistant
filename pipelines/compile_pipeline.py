from pathlib import Path

from kfp.compiler import Compiler

from pipelines.pipeline_definition import (
    predictive_maintenance_pipeline,
)


OUTPUT_PATH = (
    Path(__file__).resolve().parent
    / "predictive_maintenance_pipeline.yaml"
)


def main():
    Compiler().compile(
        pipeline_func=predictive_maintenance_pipeline,
        package_path=str(OUTPUT_PATH),
    )

    print(f"Pipeline compiled successfully: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()