"""Start the maintenance assistant API."""

from fastapi import FastAPI

from api.routers import agent

app = FastAPI(title="Predictive Maintenance AI Assistant", version="0.1.0")
app.include_router(agent.router, prefix="/chat", tags=["agent"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "predictive-maintenance-agent"}
