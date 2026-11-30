# Project Architecture & Coding Standards

## Stack

- Backend: Python FastAPI in `app/` (runs on `http://localhost:8000`).
- Frontend: React + Vite in `frontend/` (runs on `http://localhost:5173`).
- Persistence: the service uses a repository abstraction; memory and MongoDB implementations must preserve the same methods.

## Repository Boundaries

- Pydantic API contracts live in `app/models.py`.
- FastAPI routes live in `app/routes/devices.py`.
- Business rules live in `app/services/device_service.py`.
- Offline alert creation lives in `app/events.py`.
- Repository implementations live in `app/repositories/`.
- MongoDB document helpers live in `app/db/collections.py` and client setup lives in `app/db/mongo.py`.

## Frontend Conventions

- Keep all API calls centralized in `frontend/src/api/` using `import.meta.env.VITE_API_BASE_URL`.
- Never hardcode `http://localhost:8000` inside UI components.
- Match request and response payloads strictly to `app/models.py` and `app/routes/devices.py`.
- Use React functional components, hooks, TypeScript types, and explicit loading/error states for every API call.
- Never commit `.env` files. Update `frontend/.env.example` when environment variables change.

## Contract-First Workflow

Before generating API code or UI forms, inspect:

- `app/models.py` for request and response field names and types.
- `app/routes/devices.py` for endpoint paths, methods, success codes, and 404/409 behavior.
- `frontend/src/api/client.ts` for the shared fetch behavior.

## Change Discipline

- Preserve existing endpoints and service/repository contracts.
- Keep route code responsible for HTTP concerns and service code free of FastAPI types.
- Add or update focused tests for behavior changes.
- Do not add SQLAlchemy/Alembic or other database abstractions to the MongoDB implementation unless explicitly requested.
