# FounderOS AI

An AI-powered executive assistant and founder operations platform.

> **Status:** Architecture established (Prompt 0). Functional modules are being
> implemented in staged prompts. See [FEATURE_STATUS.md](FEATURE_STATUS.md) for the
> authoritative list of what is implemented and what is not.

## Stack

| Layer      | Technology                                                        |
| ---------- | ----------------------------------------------------------------- |
| Frontend   | React, TypeScript, Tailwind CSS, React Router, Vite              |
| Backend    | Python, FastAPI, Pydantic, SQLAlchemy                            |
| Database   | SQLite (development), PostgreSQL-compatible architecture         |
| Migrations | Alembic                                                           |
| AI         | Ollama (configurable local models), optional external providers  |
| Automation | APScheduler                                                       |
| Documents  | python-docx, python-pptx, openpyxl, pandas, PDF generation      |
| Deployment | Docker, Docker Compose                                            |

## Repository layout

```
founderos-ai/
├── backend/                 # FastAPI service
│   ├── app/                 # Application package (modular)
│   ├── alembic/             # Database migrations
│   ├── tests/               # Pytest suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                # React + Vite + Tailwind SPA
│   ├── src/
│   ├── Dockerfile
│   └── package.json
├── docs/                    # Supporting documentation
├── .env.example             # Environment template
├── docker-compose.yml
└── Makefile                 # Common local commands
```

## Quick start (local)

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env   # adjust values
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

## Documentation

- [Project Architecture](PROJECT_ARCHITECTURE.md)
- [Development Roadmap](DEVELOPMENT_ROADMAP.md)
- [Feature Status](FEATURE_STATUS.md)
- [API Design](API_DESIGN.md)
- [Feature Implementation Checklist](FEATURE_CHECKLIST.md)

## License

MIT — see [LICENSE](LICENSE).
