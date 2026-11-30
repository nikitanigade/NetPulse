# NetPulse

## Run locally

Run the API commands from the project root. This project has no `backend/` directory.

**Terminal 1: Backend**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
MONGO_AUTO_INIT=false REPOSITORY_BACKEND=memory uvicorn app.main:app --reload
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
