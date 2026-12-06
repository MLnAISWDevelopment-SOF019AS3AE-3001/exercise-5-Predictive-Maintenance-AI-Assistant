
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ml.inference import MachineFailurePredictor

from model_service.schemas import (
    PredictionRequest,
    PredictionResponse,
    HealthResponse,
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    app.state.predictor = MachineFailurePredictor()

    yield

    del app.state.predictor


app = FastAPI(
    title="Predictive Maintenance Model API",
    description=(
        "Machine failure prediction using an optimized "
        "Gradient Boosting classifier."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    errors = [
        {
            "type": error["type"],
            "loc": list(error["loc"]),
            "msg": error["msg"],
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={"detail": errors},
    )

@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
)
def health(request: Request):

    predictor = request.app.state.predictor

    return {
        "status": "healthy",
        "model_loaded": True,
        "model_name": predictor.model_name,
    }


@app.post(
    "/predict",
    response_model=PredictionResponse,
    tags=["Prediction"],
)
def predict(
    data: PredictionRequest,
    request: Request,
):

    predictor = request.app.state.predictor

    return predictor.predict(
        machine_type=data.type,
        air_temperature=data.air_temperature,
        process_temperature=data.process_temperature,
        rotational_speed=data.rotational_speed,
        torque=data.torque,
        tool_wear=data.tool_wear,
    )
