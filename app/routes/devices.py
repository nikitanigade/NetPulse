import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate
from app.db.session import get_db
from app.repositories.device_repository import InMemoryDeviceRepository
from app.repositories.mysql_device_repository import MySqlDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)

router = APIRouter()
memory_repository = InMemoryDeviceRepository()


def get_repository(db: Session = Depends(get_db)):
    if os.getenv("REPOSITORY_BACKEND", "memory").lower() == "mysql":
        return MySqlDeviceRepository(db)
    return memory_repository


def get_service(repository=Depends(get_repository)) -> DeviceService:
    return DeviceService(repository)


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=201,
    responses={
        409: {"description": "A device with the supplied device_id already exists"}
    },
)
def register_device(payload: DeviceCreate, service: DeviceService = Depends(get_service)) -> DeviceResponse:
    try:
        return DeviceResponse.model_validate(service.register(payload))
    except DeviceAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail=f"Device '{exc}' already exists") from exc


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(service: DeviceService = Depends(get_service)) -> list[DeviceResponse]:
    return [DeviceResponse.model_validate(device) for device in service.list()]


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def get_device(device_id: str, service: DeviceService = Depends(get_service)) -> DeviceResponse:
    try:
        return DeviceResponse.model_validate(service.get(device_id))
    except DeviceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Device '{exc}' not found") from exc


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def update_device_status(device_id: str, payload: StatusUpdate, service: DeviceService = Depends(get_service)) -> DeviceResponse:
    try:
        return DeviceResponse.model_validate(service.update_status(device_id, payload))
    except DeviceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Device '{exc}' not found") from exc


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(repository=Depends(get_repository)) -> list[AlertResponse]:
    return [AlertResponse.model_validate(alert) for alert in repository.list_alerts()]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
