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

## Run it on your computer

You need Python 3.11+ and Node.js 20+ (https://nodejs.org). Download the project (the release zip, or `git clone`), open a terminal in the project folder and run:

```bash
python3 scripts/run_local.py        # Windows: py -3.11 scripts\run_local.py
```

The first run takes a few minutes: it creates `.env` with a new random secret key, installs the packages and creates the database. Then it starts both servers and prints the address to open, `http://localhost:5173`. The first account you create becomes the founder account. Press Ctrl+C in the terminal to stop.

Everything stays on your computer: the servers listen on 127.0.0.1 only, and the data is in `backend/data/founderos.db`. Back it up with `make backup` (or `python3 scripts/backup_db.py`). AI features need Ollama running locally (see the AI Assistant page for the setup steps); without it, the rest of the app works.

To prepare without starting: `python3 scripts/run_local.py --setup-only`. To use other ports: `--api-port 8100 --web-port 5273`.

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

### Windows (PowerShell)

These are the same steps. Not yet verified on Windows in this project; please report any issue.

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\.env.example ..\.env
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then, in a second window: `cd frontend; npm install; npm run dev`.

### Docker Compose

```bash
cp .env.example .env
docker compose up --build
# First run only: download the model the AI assistant uses (until then AI features show as unavailable)
docker compose exec ollama ollama pull llama3.1
```

The compose file runs the API as a non-root user and serves the frontend with nginx on port 80.
The API is also published on port 8000. For a public deployment, publish only port 80 behind HTTPS.

## Production checklist

The app refuses to start in production (`APP_ENV=production`) unless:

- `SECRET_KEY` is a long random value (`python -c "import secrets; print(secrets.token_urlsafe(64))"`),
- `APP_DEBUG=false`,
- `SESSION_COOKIE_SECURE=true` (serve the app over HTTPS only),
- `AUTH_EXPOSE_RESET_TOKEN=false`.

In production the API reference pages (`/docs`, `/redoc`, `/openapi.json`) are turned off.
Password reset emails are sent over SMTP. Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`,
`SMTP_PASSWORD` and `SMTP_FROM` (port 465 uses implicit TLS; other ports use STARTTLS). The link points
at `FRONTEND_ORIGIN`. Without `SMTP_HOST`, a reset request reports `delivery: not_configured` and no
token is issued, so users cannot reset a password in that setup. Sending failures are logged without
the token, and the reply to the caller is the same either way, so the endpoint does not reveal which
emails have accounts.

## Backup and recovery

Documents, exports and transcripts are stored in the database, so one file holds the data.

```bash
make backup                       # writes backups/founderos-<UTC time>.db and checks it
```

Keep `.env` in a separate protected place: it holds the secret key, and a backup does not include it.

To restore: stop the API, copy the backup over `backend/data/founderos.db`, then run
`alembic upgrade head` (for a backup from an older version) and start the API again.
Test a restore on a copy before you rely on it.

## Documentation

- [Project Architecture](PROJECT_ARCHITECTURE.md)
- [Development Roadmap](DEVELOPMENT_ROADMAP.md)
- [Feature Status](FEATURE_STATUS.md)
- [API Design](API_DESIGN.md)
- [Feature Implementation Checklist](FEATURE_CHECKLIST.md)

## License

MIT — see [LICENSE](LICENSE).
