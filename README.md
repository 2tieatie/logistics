## Scope and Intent

The goal was to take one of ShipEngine documented endpoints and implement it end-to-end:

- preserve the request/response contract
- process the request through a clear service layer
- persist results transactionally
- enforce authentication and authorization
- keep the system observable and testable

---

## Architecture

The project follows a layered architecture:

-> HTTP (FastAPI routers)  
-> Services (Business)
-> DB Repos  

Key principles:

- routers contain no business logic
- repositories contain no domain rules
- all IO is fully async 
- transactional boundaries are explicit
- dependencies are injected, not imported implicitly

---

## Implemented Functionality

### Authentication

- User registration and login
- JWT auth (Bearer)
- Passwords are hashed using Argon2
- All protected endpoints require auth
- Resources are scoped to the owning user

### Address Validation

Based on the ShipEngine Address Validation contract:

- POST /v1/addresses/validate
- Accepts a list of addresses using the ShipEngine schema
- Performs basic validation and normalization
- Persists validation requests and results
- Returns responses in the same structural format as required
---

## Data and Transactions

- PostgreSQL as DB
- async SQLAlchemy 2.x 
- All writes are executed inside explicit transactions
- Rollbacks are guaranteed on failure
- UUIDs are used as primary keys
- Timestamps are managed consistently across entities
- Alenbic schema management 
---

## Type Safety

The entire codebase is strictly typed:

- type hints are present on all public interfaces
- Pydantic models are used as boundaries between layers
- mypy is configured to run in strict mode
- Any is avoided except where unavoidable at external boundaries

---

## Security Considerations

The service includes security baseline described below:

- JWT auth
- ownership checks at the service layer
- Pydantic request validation
- login rate limiting to mitigate brute-force attempts
- correlation IDs for request tracing
- structured logging
---

## Seeding

A seed script is included to simplify local testing:

- creates a test user
- inserts a sample address validation record
---

## Testing

Both unit and integration tests are provided.

### Unit tests

- focus on service-layer behavior
- Repos are mocked
- No DB or HTTP involved

### Integration tests

- run against a real async Postgres DB
- cover auth flow
- cover the address validation endpoint
- validate auth boundaries

## Running the Service

### Local

1. Install dependencies  
2. Set environment variables (DATABASE_URL, JWT_SECRET, etc.)  
3. Run migrations  
4. Seed the database  
5. Start the server with Uvicorn  

**Docker for deployemnt included

### Prerequisites

- Python 3.11+
- PostgreSQL
- Redis

### Using Docker (Cross-Platform)

The easiest way to run the service is using Docker.

```bash
# Build the image
docker build -t address-service .

# Run the container (ensure .env exists)
docker run -d -p 8000:8000 --env-file .env address-service
```

### Local Development

#### macOS / Linux

1. **Setup Virtual env**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -e ".[dev]"
   ```

2. **Config**
   ```bash
   cp .env.example .env
   # Edit .env with your DB/Redis credentials
   ```

3. **Init DB**
   ```bash
   alembic upgrade head
   python3 -m scripts.seed
   ```

4. **Run Server**
   ```bash
   uvicorn app.main:app --reload
   ```

#### Windows (PowerShell)

1. **Setup Virtual env**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -e ".[dev]"
   ```

2. **Config**
   ```powershell
   copy .env.example .env
   # Edit .env with your DB/Redis creds
   ```

3. **Init DB**
   ```powershell
   alembic upgrade head
   python -m scripts.seed
   ```

4. **Run Server**
   ```powershell
   uvicorn app.main:app --reload
   ```

**Made with 🐍 & ❤️.**
