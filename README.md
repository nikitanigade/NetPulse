# NetPulse Full-Stack

NetPulse is a FastAPI backend and React + Vite dashboard for registering devices, updating their status, and viewing offline alerts. It does not ping real devices.

## Run locally

Requirements: Python 3.10+, Node.js, and npm. Run the backend commands from the repository root.

**Terminal 1: Backend**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Terminal 2: Frontend**

```bash
cd frontend
npm install
npm run dev
```

- Frontend: <http://localhost:5173>
- Backend: <http://localhost:8000>
- Swagger: <http://localhost:8000/docs>

## API

Available endpoints: `POST /devices`, `GET /devices`, `GET /devices/{device_id}`, `PATCH /devices/{device_id}/status`, `GET /alerts`, and `GET /health`. Swagger provides request schemas and response details.

## Storage

In-memory storage is the default and clears when the API restarts. For persistence, run MongoDB and set `REPOSITORY_BACKEND=mongo` and `MONGODB_URI` in `.env` (see `.env.example`).

## Tests

```bash
python -m pytest -q
```

```bash
cd frontend
npm run build
```
