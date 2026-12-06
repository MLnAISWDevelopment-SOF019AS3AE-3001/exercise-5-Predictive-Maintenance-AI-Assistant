FROM python:3.12.16-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

COPY requirements-inference.txt .

RUN python -m pip install --no-cache-dir \
    -r requirements-inference.txt

COPY ml/__init__.py ./ml/
COPY ml/config.py ./ml/
COPY ml/preprocessing.py ./ml/
COPY ml/evaluation.py ./ml/
COPY ml/evaluate_final.py ./ml/
COPY ml/inference.py ./ml/

COPY model_service/__init__.py ./model_service/
COPY model_service/main.py ./model_service/
COPY model_service/schemas.py ./model_service/

COPY models/selected/model.joblib ./models/selected/
COPY models/selected/metadata.json ./models/selected/

RUN chmod -R a+rX /app

USER 10001

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "model_service.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
