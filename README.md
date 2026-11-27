# NetPulse

NetPulse is a beginner-friendly network monitoring architecture exercise. It
does not ping devices or use a database; devices and alerts live in memory and
are lost when the application process restarts. Run one application process:
separate workers have separate in-memory data.

## Setup and start

From the project root, create and activate a virtual environment and select it
as the Python interpreter in VS Code:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. Open
http://127.0.0.1:8000/docs for Swagger UI or
http://127.0.0.1:8000/openapi.json for the generated API contract. FastAPI
generates the OpenAPI schema from the routes, response declarations, and
Pydantic models. The six operations are:

- `POST /devices` (201; 409 for a duplicate ID)
- `GET /devices`
- `GET /devices/{device_id}` (404 if missing)
- `PATCH /devices/{device_id}/status` (404 if missing)
- `GET /alerts`
- `GET /health`

## Swagger walkthrough

Restart the server for a clean in-memory state, then use **Try it out** in
Swagger to register a device with `POST /devices`:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect 201. For `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit
`{"status": "offline"}`. Expect 200 and an offline device. Repeat the same
PATCH, then call `GET /alerts`: there is exactly one alert. Registering the same
ID again returns 409. An initially offline device does not produce an alert;
another alert is created if the device goes online and later offline again.

## Tests

```sh
python -m pytest -q
```

Each service test uses a fresh repository; API tests use a fresh application.
Validation rejects invalid IPv4 addresses, device types, and status values with
HTTP 422.

## Architecture

This is one deployable modular monolith, organized by responsibility:

- **Routes** accept HTTP requests, validate models, and translate business
  errors to HTTP responses.
- **Service** enforces uniqueness and detects online-to-offline transitions,
  independently of HTTP.
- **Repository** owns the in-memory device dictionary and alert list, returning
  copies to callers.
- **Events** create timestamped offline alerts through the repository.

A future database repository can implement the `DeviceRepository` protocol and
be injected into `DeviceService`; the service's business rules need not change.
Persistent storage would also need appropriate transactional/concurrency
handling. This exercise is not a production monitoring platform.
