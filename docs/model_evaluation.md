# Predictive Maintenance — Model Evaluation

## Dataset

- Dataset: AI4I 2020 Predictive Maintenance Dataset
- Total samples: 10,000
- Input features: 6
- Target: Machine failure
- Failure samples: 339 (3.39%)
- Random state: 42

### Dataset split

| Subset | Samples | Percentage |
|---|---:|---:|
| Training | 7,000 | 70% |
| Validation | 1,500 | 15% |
| Test | 1,500 | 15% |

The dataset was split using stratified sampling to preserve the target class distribution.

Dataset SHA-256:

`9724b2eb4479a21bf4c3266bcc68ac60a96de4453a5642dc8f4304362728c966`

## Model experiments

The following classifiers were evaluated using validation data and tracked with MLflow.

| Model | Precision | Recall | F1 |
|---|---:|---:|---:|
| Dummy Classifier | 0.0000 | 0.0000 | 0.0000 |
| Logistic Regression | 0.6364 | 0.1373 | 0.2258 |
| Balanced Logistic Regression | 0.1365 | 0.7255 | 0.2298 |
| Random Forest | 0.7857 | 0.4314 | 0.5570 |
| Balanced Random Forest | 0.6889 | 0.6078 | 0.6458 |
| Gradient Boosting | 0.8824 | 0.5882 | 0.7059 |
| Optimized Gradient Boosting | 0.8039 | 0.8039 | 0.8039 |

## Selected model

Optimized Gradient Boosting was selected based on validation performance, particularly F1 score, recall and average precision.

Hyperparameters were optimized using GridSearchCV with three-fold stratified cross-validation and average precision as the scoring metric.

### Configuration

- Algorithm: GradientBoostingClassifier
- Number of estimators: 300
- Learning rate: 0.05
- Maximum tree depth: 3
- Random state: 42
- Classification threshold: 0.25
- Scikit-learn version: 1.9.1

The classification threshold was selected using validation data to balance failure detection and false alarms, prioritizing failure detection.

## Final holdout evaluation

The final evaluation was performed using the serialized model artifact produced by Kubeflow. The model was not retrained or tuned using the test dataset.

| Metric | Validation | Test |
|---|---:|---:|
| Accuracy | 0.9867 | 0.9820 |
| Precision | 0.8039 | 0.7222 |
| Recall | 0.8039 | 0.7647 |
| F1 score | 0.8039 | 0.7429 |
| ROC-AUC | 0.9785 | 0.9745 |
| Average precision | 0.8409 | 0.7727 |

### Test confusion matrix

| Actual / Predicted | Normal | Failure |
|---|---:|---:|
| Normal | 1434 | 15 |
| Failure | 12 | 39 |

The model correctly classified 1,473 of 1,500 test samples and detected 39 of 51 actual machine failures.

## Reproducibility

- MLflow experiment: exercise-5-predictive-maintenance
- MLflow training run ID: `a7d5378e526641f3996395757e147bbe`
- Kubeflow run ID: `5bfcc000-379b-4e7e-b531-af9696cbd66d`
- Training image: `ghcr.io/samir-bk/predictive-maintenance-training:v4-amd64`

Validation metrics were reproduced across local, Docker and Kubeflow execution environments.

The trained preprocessing pipeline and classifier were serialized together as `model.joblib`. The corresponding `metadata.json` contains the feature schema, classification threshold and validation metrics.

## Software quality

The ML implementation passed 41 automated tests covering preprocessing, evaluation, model serialization, artifact validation and classification threshold behavior.

The final implementation subsequently passed all 76 automated regression tests, including model inference, REST API endpoints, input validation and non-finite input handling.

## Limitations

- The AI4I dataset is synthetic and may not represent real industrial operating conditions.
- The dataset is highly imbalanced.
- The model missed 12 of 51 failures in the holdout dataset.
- Dataset-wide exploratory analysis was performed before model training, but holdout samples were excluded from model fitting and threshold optimization.
- The model predicts the dataset's machine failure label rather than remaining useful life or failure timing.
- The classification threshold must be applied consistently during inference.
- Real-world deployment would require additional validation, monitoring and domain-specific failure cost analysis.

The model is suitable for demonstrating an ML-powered predictive maintenance assistant but requires further validation before use in real industrial environments.
