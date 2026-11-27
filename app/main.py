from fastapi import FastAPI

from app.models import HealthResponse
from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import router
from app.services.device_service import DeviceService


def create_app() -> FastAPI:
    application = FastAPI(title="NetPulse")
    application.state.device_service = DeviceService(InMemoryDeviceRepository())
    application.include_router(router)

    @application.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(status="ok")

    return application


app = create_app()
