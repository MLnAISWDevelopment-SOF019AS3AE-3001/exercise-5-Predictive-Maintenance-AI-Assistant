
import pandas as pd

from ml.config import FEATURE_COLUMNS, MODEL_DIR
from ml.evaluate_final import load_selected_model


class MachineFailurePredictor:

    def __init__(self, model_dir=MODEL_DIR / "selected"):
        self.pipeline, self.metadata = load_selected_model(
            model_dir
        )

        self.threshold = self.metadata[
            "classification_threshold"
        ]

        self.model_name = self.metadata["model_name"]

    def predict(
        self,
        machine_type: str,
        air_temperature: float,
        process_temperature: float,
        rotational_speed: float,
        torque: float,
        tool_wear: float,
    ) -> dict:

        machine_data = {
            "Type": machine_type,
            "Air temperature": air_temperature,
            "Process temperature": process_temperature,
            "Rotational speed": rotational_speed,
            "Torque": torque,
            "Tool wear": tool_wear,
        }

        input_df = pd.DataFrame(
            [machine_data],
            columns=FEATURE_COLUMNS,
        )

        failure_probability = float(
            self.pipeline.predict_proba(input_df)[0, 1]
        )

        if self.threshold is None:
            prediction = int(
                self.pipeline.predict(input_df)[0]
            )
        else:
            prediction = int(
                failure_probability >= self.threshold
            )

        return {
            "prediction": prediction,
            "failure_probability": failure_probability,
            "classification_threshold": self.threshold,
            "model_name": self.model_name,
        }
