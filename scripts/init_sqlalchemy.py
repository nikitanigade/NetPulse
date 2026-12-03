#!/usr/bin/env python3
"""
Quick start script to initialize SQLAlchemy database and test CRUD operations.

Usage:
    python scripts/init_sqlalchemy.py

This script:
1. Creates all tables in the database
2. Demonstrates the four core CRUD patterns
3. Shows transaction usage
"""

import asyncio
from datetime import datetime, timezone

from app.db.sqlalchemy import engine, async_session_factory
from app.db.init_sqlalchemy import create_tables
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.db.sqlalchemy_patterns import (
    create_device_with_onboarding_alert,
    read_device_by_id,
    read_active_devices_with_alerts,
    update_device_status_atomic,
    delete_device_and_alerts_atomic,
    handle_offline_transition,
)


async def main():
    """Run demonstrations of SQLAlchemy 2.0 async patterns."""
    
    print("=" * 70)
    print("SQLAlchemy 2.0 Async CRUD & Transaction Patterns - Quick Start")
    print("=" * 70)
    print()
    
    # Step 1: Create tables
    print("Step 1: Creating database tables...")
    try:
        await create_tables()
        print("✓ Tables created successfully")
    except Exception as e:
        print(f"✗ Error creating tables: {e}")
        return
    print()
    
    # Step 2: CREATE + FLUSH demo
    print("Step 2: CREATE + FLUSH Pattern")
    print("-" * 70)
    async with async_session_factory() as db:
        try:
            node1 = await create_device_with_onboarding_alert(
                db,
                device_id="CORE-RTR-01",
                hostname="core-router-01",
                ip_address="10.0.0.1"
            )
            print(f"✓ Created device: {node1.device_id} with ID: {node1.id}")
            print(f"  - Device type: {node1.device_type}")
            print(f"  - IP Address: {node1.ip_address}")
            print(f"  - Status: {node1.status}")
            print("  - Auto-generated onboarding alert created in same transaction")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    # Step 3: READ ONE demo
    print("Step 3: READ ONE Pattern")
    print("-" * 70)
    async with async_session_factory() as db:
        try:
            node = await read_device_by_id(db, "CORE-RTR-01")
            if node:
                print(f"✓ Found device: {node.device_id}")
                print(f"  - Name: {node.name}")
                print(f"  - Status: {node.status}")
                print(f"  - Created: {node.created_at}")
            else:
                print("✗ Device not found")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    # Step 4: CREATE multiple devices for READ MANY
    print("Step 4: Creating additional devices for READ MANY demo...")
    async with async_session_factory() as db:
        devices_to_create = [
            ("BRANCH-RTR-01", "branch-router-01", "192.168.1.1"),
            ("BRANCH-RTR-02", "branch-router-02", "192.168.2.1"),
            ("CORE-SW-01", "core-switch-01", "10.0.1.1"),
        ]
        try:
            for device_id, hostname, ip_addr in devices_to_create:
                node = await create_device_with_onboarding_alert(
                    db, device_id=device_id, hostname=hostname, ip_address=ip_addr
                )
                print(f"✓ Created: {device_id}")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    # Step 5: READ MANY demo
    print("Step 5: READ MANY Pattern (with eager loading)")
    print("-" * 70)
    async with async_session_factory() as db:
        try:
            nodes = await read_active_devices_with_alerts(db, offset=0, limit=10)
            print(f"✓ Found {len(nodes)} active devices:")
            for node in nodes:
                print(f"  - {node.device_id}: {node.name} ({node.ip_address}) - {node.status}")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    # Step 6: ATOMIC UPDATE demo
    print("Step 6: ATOMIC UPDATE Pattern")
    print("-" * 70)
    async with async_session_factory() as db:
        try:
            updated = await update_device_status_atomic(
                db, "CORE-RTR-01", "offline"
            )
            if updated:
                print(f"✓ Updated {updated.device_id}")
                print(f"  - New status: {updated.status}")
                print(f"  - Updated at: {updated.updated_at}")
            else:
                print("✗ Device not found")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    # Step 7: Transaction with conditional logic
    print("Step 7: Complex Transaction (online → offline transition)")
    print("-" * 70)
    async with async_session_factory() as db:
        try:
            # First, set to online
            await update_device_status_atomic(db, "BRANCH-RTR-01", "online")
            
            # Then transition to offline (should create alert)
            alert = await handle_offline_transition(db, "BRANCH-RTR-01")
            if alert:
                print(f"✓ Created alert for status transition:")
                print(f"  - Device: {alert.device_id}")
                print(f"  - Severity: {alert.severity}")
                print(f"  - Message: {alert.message}")
            else:
                print("ℹ No alert created (device already offline or not found)")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    # Step 8: READ alerts
    print("Step 8: Listing all alerts")
    print("-" * 70)
    async with async_session_factory() as db:
        from sqlalchemy import select
        from app.models.sqlalchemy_models import AlertEvent
        
        try:
            stmt = select(AlertEvent).order_by(AlertEvent.timestamp.desc()).limit(10)
            result = await db.execute(stmt)
            alerts = result.scalars().all()
            
            print(f"✓ Found {len(alerts)} alerts:")
            for alert in alerts:
                print(f"  - [{alert.severity}] {alert.device_id}: {alert.message}")
                print(f"    Timestamp: {alert.timestamp}")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    # Step 9: ATOMIC DELETE demo
    print("Step 9: ATOMIC DELETE Pattern (delete device + related alerts)")
    print("-" * 70)
    async with async_session_factory() as db:
        try:
            deleted = await delete_device_and_alerts_atomic(db, "BRANCH-RTR-02")
            if deleted:
                print(f"✓ Deleted BRANCH-RTR-02 and all associated alerts")
            else:
                print("✗ Device not found")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    # Step 10: Final device list
    print("Step 10: Final device inventory")
    print("-" * 70)
    async with async_session_factory() as db:
        from sqlalchemy import select
        from app.models.sqlalchemy_models import DeviceNode
        
        try:
            stmt = select(DeviceNode).order_by(DeviceNode.created_at.desc())
            result = await db.execute(stmt)
            devices = result.scalars().all()
            
            print(f"✓ Total devices: {len(devices)}")
            for device in devices:
                print(f"  - {device.device_id}: {device.name}")
                print(f"    Status: {device.status} | Type: {device.device_type}")
                print(f"    IP: {device.ip_address} | Created: {device.created_at}")
        except Exception as e:
            print(f"✗ Error: {e}")
    print()
    
    print("=" * 70)
    print("Quick start complete!")
    print()
    print("Next steps:")
    print("  1. Review the patterns in app/db/sqlalchemy_patterns.py")
    print("  2. Check the repository implementation in")
    print("     app/repositories/sqlalchemy_device_repository.py")
    print("  3. Run tests: python -m pytest tests/test_sqlalchemy_repository.py -v")
    print("  4. Read the full guide: SQLALCHEMY_ASYNC_GUIDE.md")
    print("=" * 70)
    
    # Cleanup
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
