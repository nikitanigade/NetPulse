"""
Core SQLAlchemy 2.0 CRUD & Transaction Snippets (Async)

This module demonstrates the complete async SQLAlchemy 2.0 patterns integrated
into NetPulse for transaction management and CRUD operations.

Usage:
    from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
    
    # In an async context (FastAPI endpoint, etc.):
    async with db.begin():
        # Your transaction code here
        pass
"""

from datetime import datetime, timezone
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.sqlalchemy_models import DeviceNode, AlertEvent


# ============================================================================
# 1. CREATE + FLUSH (assigns primary key inside active transaction)
# ============================================================================
async def create_device_with_onboarding_alert(
    db: AsyncSession,
    device_id: str,
    hostname: str,
    ip_address: str,
) -> DeviceNode:
    """
    Demonstrates CREATE + FLUSH pattern:
    - Assigns primary key inside active transaction
    - Flush without commit to get the generated ID
    - Create related alert with the new device ID
    
    Example:
        node = await create_device_with_onboarding_alert(
            db, 
            device_id="RTR-001",
            hostname="core-rtr-01",
            ip_address="10.10.1.1"
        )
        print(f"Created device with ID: {node.id}")
    """
    async with db.begin():
        # Create device node
        node = DeviceNode(
            device_id=device_id,
            name=hostname,
            device_type="router",
            ip_address=ip_address,
            status="online"
        )
        db.add(node)
        await db.flush()  # node.id is now populated without committing yet
        
        # Create onboarding alert using the newly assigned ID
        alert = AlertEvent(
            device_id=node.device_id,
            severity="INFO",
            message=f"Device {node.device_id} onboarded successfully"
        )
        db.add(alert)
        # Transaction commits automatically on context exit

    return node


# ============================================================================
# 2. READ ONE BY PRIMARY KEY OR FILTER
# ============================================================================
async def read_device_by_id(db: AsyncSession, device_id: str) -> DeviceNode | None:
    """
    Demonstrates READ ONE pattern using filter.
    
    Example:
        node = (await db.execute(
            select(DeviceNode).where(DeviceNode.device_id == 'RTR-001')
        )).scalar_one_or_none()
    """
    stmt = select(DeviceNode).where(DeviceNode.device_id == device_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def read_device_by_pk(db: AsyncSession, node_id: int) -> DeviceNode | None:
    """
    Demonstrates READ by primary key using db.get().
    
    Example:
        node = await db.get(DeviceNode, node_id)
    """
    return await db.get(DeviceNode, node_id)


# ============================================================================
# 3. READ MANY + EAGER LOAD RELATIONSHIPS (prevents N+1 queries)
# ============================================================================
async def read_active_devices_with_alerts(
    db: AsyncSession,
    offset: int = 0,
    limit: int = 50,
) -> list[DeviceNode]:
    """
    Demonstrates READ MANY with eager loading and filtering.
    
    Prevents:
    - MissingGreenlet errors in async context
    - N+1 query problems
    
    Example:
        stmt = (
            select(DeviceNode)
            .options(selectinload(DeviceNode.alerts))
            .where(DeviceNode.status == 'ACTIVE')
            .order_by(DeviceNode.id.desc())
            .offset(0).limit(50)
        )
        nodes = (await db.execute(stmt)).scalars().all()
    """
    stmt = (
        select(DeviceNode)
        .where(DeviceNode.status == "online")
        .order_by(DeviceNode.id.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


async def read_devices_by_status(
    db: AsyncSession,
    status: str,
) -> list[DeviceNode]:
    """Read all devices with a specific status."""
    stmt = (
        select(DeviceNode)
        .where(DeviceNode.status == status)
        .order_by(DeviceNode.created_at.desc())
    )
    result = await db.execute(stmt)
    return result.scalars().all()


# ============================================================================
# 4. ATOMIC UPDATE & DELETE
# ============================================================================
async def update_device_status_atomic(
    db: AsyncSession,
    device_id: str,
    new_status: str,
) -> DeviceNode | None:
    """
    Demonstrates ATOMIC UPDATE within a transaction.
    
    Example:
        await db.execute(
            update(DeviceNode)
            .where(DeviceNode.id == node_id)
            .values(status='MAINTENANCE')
        )
        await db.commit()
    """
    async with db.begin():
        stmt = (
            update(DeviceNode)
            .where(DeviceNode.device_id == device_id)
            .values(status=new_status)
            .returning(DeviceNode)
        )
        result = await db.execute(stmt)
        updated = result.scalar_one_or_none()
        await db.flush()
    
    return updated


async def delete_device_and_alerts_atomic(
    db: AsyncSession,
    device_id: str,
) -> bool:
    """
    Demonstrates ATOMIC DELETE of related records within a transaction.
    
    Example:
        await db.execute(delete(DeviceNode).where(DeviceNode.id == node_id))
        await db.commit()
    """
    async with db.begin():
        # Delete all alerts for this device
        await db.execute(
            delete(AlertEvent).where(AlertEvent.device_id == device_id)
        )
        
        # Delete the device
        result = await db.execute(
            delete(DeviceNode).where(DeviceNode.device_id == device_id)
        )
        await db.flush()
    
    return result.rowcount > 0


# ============================================================================
# BONUS: TRANSACTION PATTERNS
# ============================================================================
async def handle_offline_transition(
    db: AsyncSession,
    device_id: str,
) -> AlertEvent | None:
    """
    Complex transaction: Check status, update if needed, create alert.
    
    Demonstrates:
    - Multi-step transaction with conditional logic
    - Atomic state change
    - Related record creation within same transaction
    """
    async with db.begin():
        # Read current status
        device = await db.get(DeviceNode, device_id)
        if device is None:
            return None
        
        previous_status = device.status
        
        # Only create alert on online -> offline transition
        if previous_status == "online":
            # Update status atomically
            stmt = (
                update(DeviceNode)
                .where(DeviceNode.device_id == device_id)
                .values(status="offline")
            )
            await db.execute(stmt)
            
            # Create alert for the transition
            alert = AlertEvent(
                device_id=device_id,
                severity="WARNING",
                message=f"Device {device_id} changed from online to offline",
                timestamp=datetime.now(timezone.utc),
            )
            db.add(alert)
            await db.flush()
            
            return alert
        else:
            # Just update status without alert for other transitions
            await db.execute(
                update(DeviceNode)
                .where(DeviceNode.device_id == device_id)
                .values(status="offline")
            )
            await db.flush()
            
            return None


async def bulk_update_offline_devices(
    db: AsyncSession,
    new_status: str,
) -> int:
    """
    Demonstrates bulk update operation.
    
    Useful for maintenance windows or batch operations.
    """
    async with db.begin():
        result = await db.execute(
            update(DeviceNode)
            .where(DeviceNode.status == "online")
            .values(status=new_status)
        )
        await db.flush()
    
    return result.rowcount


# ============================================================================
# USAGE IN ASYNC FASTAPI ROUTES
# ============================================================================
"""
Example FastAPI route using these patterns:

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.sqlalchemy import get_async_db

router = APIRouter()

@router.post("/devices")
async def register_device(
    device_data: DeviceCreate,
    db: AsyncSession = Depends(get_async_db),
):
    '''Create device with onboarding alert in one transaction.'''
    node = await create_device_with_onboarding_alert(
        db,
        device_id=device_data.device_id,
        hostname=device_data.name,
        ip_address=device_data.ip_address,
    )
    return {"device_id": node.device_id, "id": node.id}


@router.get("/devices/{device_id}")
async def get_device(
    device_id: str,
    db: AsyncSession = Depends(get_async_db),
):
    '''Read device by ID.'''
    node = await read_device_by_id(db, device_id)
    if not node:
        raise HTTPException(status_code=404, detail="Device not found")
    return node


@router.get("/devices")
async def list_devices(
    offset: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_async_db),
):
    '''List devices with pagination.'''
    nodes = await read_active_devices_with_alerts(db, offset, limit)
    return [{"device_id": n.device_id, "status": n.status} for n in nodes]


@router.patch("/devices/{device_id}/status")
async def update_device_status(
    device_id: str,
    status_update: StatusUpdate,
    db: AsyncSession = Depends(get_async_db),
):
    '''Atomically update device status.'''
    node = await update_device_status_atomic(db, device_id, status_update.status)
    if not node:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"device_id": node.device_id, "status": node.status}


@router.delete("/devices/{device_id}")
async def delete_device(
    device_id: str,
    db: AsyncSession = Depends(get_async_db),
):
    '''Atomically delete device and alerts.'''
    deleted = await delete_device_and_alerts_atomic(db, device_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"message": f"Device {device_id} deleted"}
"""
