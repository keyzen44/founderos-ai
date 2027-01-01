# FounderOS AI — Project Architecture

## 1. Purpose and scope

FounderOS AI is an AI-powered executive assistant and founder operations platform.
It combines an operational workspace (calendar, meetings, tasks, stakeholders,
documents, spreadsheets, research, reporting) with a central AI assistant that can
read authorized application data and, with explicit confirmation, create records.

This document defines the target architecture. It is the reference for all stages.
Where the current implementation diverges, [FEATURE_STATUS.md](FEATURE_STATUS.md)
records the actual state.

## 2. Guiding principles

1. **Modularity.** Every module owns its models, schemas, services, API routes and
   tests. Cross-module access goes through service functions, never direct ORM
   imports from another module.
2. **Real data.** No invented records. Empty databases render explicit empty states.
3. **Authorization by default.** Every protected endpoint resolves the current user
   and checks a permission. Ownership and role are evaluated server-side.
4. **AI is assisted, not autonomous.** AI can propose; humans confirm. AI never
   writes to the database without a validated tool call and, for sensitive actions,
   explicit user confirmation.
5. **Graceful degradation.** If Ollama, a research provider, SMTP or an external
   integration is unavailable, the rest of the application keeps working and the UI
   states the limitation clearly.
6. **No paid mandatory dependency.** All core features run fully local.

## 3. System context

```
┌────────────────────────────┐        HTTPS/JSON        ┌──────────────────────────┐
│  React SPA (Vite build)    │  ───────────────────────▶ │  FastAPI application      │
│  - React Router            │  ◀─────────────────────── │  - API routers (v1)       │
│  - Tailwind UI             │   session cookie + CSRF   │  - Service layer          │
│  - React Query / fetch     │                           │  - Permission guards      │
└────────────────────────────┘                           └───────────┬──────────────┘
                                                                     │ SQLAlchemy
                                                            ┌────────▼─────────┐
                                                            │  SQLite / PG     │
                                                            └──────────────────┘
                                                                     │
                    ┌───────────────────┬───────────────────┬────────┴─────────┐
                    │ Ollama (local LLM)│ Research provider │ APScheduler jobs │
                    └───────────────────┴───────────────────┴──────────────────┘
```

## 4. Backend architecture

### 4.1 Layering

```
app/
├── main.py                # FastAPI app factory, middleware, router mount
├── config.py              # pydantic-settings, env-driven configuration
├── database.py            # engine, SessionLocal, get_db dependency
├── dependencies.py        # current_user, require_permission, pagination
├── core/
│   ├── security.py        # password hashing, session tokens, CSRF
│   ├── permissions.py     # role → permission matrix, checks
│   ├── audit.py           # audit log writer
│   ├── rate_limit.py      # in-memory / Redis-backed limiter
│   └── errors.py          # domain exceptions → HTTP responses
├── models/                # SQLAlchemy ORM, one file per aggregate
├── schemas/               # Pydantic request/response models
├── api/
│   └── v1/
│       ├── auth.py
│       ├── users.py
│       ├── dashboard.py
│       ├── calendar.py
│       ├── meetings.py
│       ├── tasks.py
│       ├── stakeholders.py
│       ├── documents.py
│       ├── spreadsheets.py
│       ├── research.py
│       ├── presentations.py
│       ├── reports.py
│       ├── search.py
│       ├── notifications.py
│       ├── approvals.py
│       ├── automations.py
│       ├── ai.py
│       └── settings.py
└── services/              # business logic, one module per domain
```

Rules:

- Routers parse/validate input with Pydantic and delegate to services.
- Services contain transactions and authorization checks.
- Models never leak directly to the API; schemas control serialization.
- Background work is dispatched to APScheduler, never `asyncio.create_task` in a
  request handler.

### 4.2 Data access

- SQLAlchemy 2.0 declarative models with `Mapped`/`mapped_column`.
- One `Base` for all models. Common columns (`id`, `created_at`, `updated_at`,
  `created_by`, `is_deleted`) come from mixins.
- Soft delete via `is_deleted` for records that must retain history.
- Alembic autogenerate in development; reviewed migrations committed.
- All queries are scoped by organization/owner in the service layer.

### 4.3 Authentication and authorization

- Passwords hashed with bcrypt (adaptive cost).
- Session token is a cryptographically random value stored hashed in the database;
  the raw token is delivered in an HTTP-only, SameSite cookie.
- Sliding expiration with absolute cap.
- CSRF protection for cookie-authenticated mutating requests (double-submit token).
- Role-based permissions: `FOUNDER`, `EXECUTIVE_ASSISTANT`, `TEAM_MEMBER`.
- Permission checks are declarative dependencies (`require_permission("tasks:create")`)
  and also re-checked inside services for resource-level ownership.

### 4.4 AI provider architecture

```
app/services/ai/
├── provider.py        # AIProvider protocol + registry
├── ollama_provider.py # Ollama /api/chat, /api/tags
├── openai_provider.py # optional external provider
├── models_config.py   # model settings CRUD
├── prompts.py         # prompt templates
├── tools.py           # tool schemas, argument validation
├── orchestrator.py    # intent routing, context assembly
└── safety.py          # confirmation requirements, denylist
```

- The provider is selected by `AI_PROVIDER`; failure of one provider surfaces a
  structured error, never a fabricated answer.
- AI responses that request a mutation are returned as a **proposal** with a
  confirmation token. The client must call the normal REST endpoint with that token.
- AI has no direct database access; it calls the same service functions exposed as
  tools, each validated against the caller's permissions.

### 4.5 Automation engine

- APScheduler `AsyncIOScheduler` with a SQLAlchemy job store.
- Jobs are idempotent: each run records an execution row; a unique key prevents
  duplicate notifications/tasks within a window.
- Workflows: daily briefing, deadline reminders, meeting follow-up, stakeholder
  follow-up, weekly report, meeting change alerts.
- Users can enable/disable/configure each workflow; failures are recorded and
  retryable from the execution history.

## 5. Frontend architecture

```
frontend/src/
├── main.tsx
├── App.tsx                 # router + providers
├── api/                    # typed fetch client, endpoints
├── components/
│   ├── ui/                 # Button, Input, Select, Modal, Badge, Tooltip, Toast,
│   │                       # Table, Card, EmptyState, ErrorState, Spinner,
│   │                       # ConfirmDialog
│   ├── layout/             # AppShell, Sidebar, Topbar, MobileNav, ProfileMenu,
│   │                       # SearchPalette, NotificationCenter, ThemeSwitcher
│   └── shared/             # charts, date pickers, file upload, guards
├── layouts/                # PublicLayout, DashboardLayout
├── pages/                  # one folder per sidebar module
├── hooks/                  # useAuth, useTheme, useToast, useDebounce
├── stores/                 # auth + UI state (Zustand)
├── lib/                    # utils, formatters, constants
└── styles/                 # Tailwind entry, design tokens
```

Design system: deep navy (`#0B1220` family) and muted indigo accents, neutral
surfaces, 8px spacing scale, rounded-xl cards, subtle borders and shadows,
light/dark themes via CSS variables, restrained transitions, WCAG AA contrast.
Responsive breakpoints: mobile `<640`, tablet `640–1024`, desktop `>1024`.

Every page implements loading, empty, error and success states. Navigation items
that are not yet implemented render a clearly labelled "Coming soon" page rather
than a dead button.

## 6. Data model overview

Core (Prompt 2): `users`, `roles`, `permissions`, `role_permissions`,
`user_settings`, `sessions`, `audit_logs`.

Operational: `meetings`, `meeting_attendees`, `meeting_notes`, `meeting_action_items`,
`tasks`, `subtasks`, `task_comments`, `task_attachments`, `stakeholders`,
`stakeholder_requests`, `stakeholder_communications`, `documents`,
`document_versions`, `spreadsheets`, `spreadsheet_rows`, `research_reports`,
`presentations`, `slides`, `notifications`, `approvals`, `approval_comments`,
`automation_workflows`, `automation_executions`, `ai_conversations`, `ai_messages`.

All tables carry `created_at`, `updated_at`, `created_by`, and where relevant
`is_deleted` and `owner_id`/`organization_id` for authorization scoping.

## 7. Security architecture

- Environment-based configuration only; no secrets in code.
- Input validation at the schema boundary (Pydantic + custom constraints).
- Parameterized ORM queries; no string-concatenated SQL.
- File uploads: type allowlist, size cap, stored outside the web root, scanned
  name sanitization, served through an authorized download endpoint.
- Rate limiting on auth and AI endpoints.
- Audit logging of authentication events, approvals, and sensitive mutations;
  logs never contain passwords, tokens, or personal secrets.
- CORS restricted to configured origins; credentials allowed only for those origins.

## 8. Deployment architecture

- `Dockerfile` per service, multi-stage, non-root user.
- `docker-compose.yml` with `backend`, `frontend` (nginx), `db` (PostgreSQL),
  and an optional `ollama` service.
- Persisted volumes for the database, uploads, and exports.
- Migrations run on backend startup (idempotent `alembic upgrade head`).
- Health checks for each service; reverse proxy terminates TLS in production.

## 9. Testing strategy

- Backend: pytest + httpx `ASGITransport`; unit tests for services, integration
  tests for every endpoint, authorization tests per role, migration tests.
- Frontend: Vitest + React Testing Library for components and hooks; Playwright
  for critical end-to-end journeys.
- Every stage runs the full suite before it is reported complete.
