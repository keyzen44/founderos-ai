# FounderOS AI — Development Roadmap

Staged delivery. Each stage is implemented, tested, and reported before the next
begins. Status markers: `☐` not started, `◐` in progress, `☑` complete.

## Stage 0 — Repository inspection and planning

- [x] Inspect repository structure and existing code.
- [x] Identify existing frameworks, dependencies, routes, models, auth, components.
- [x] Identify broken, incomplete, duplicate, or unused files.
- [x] Determine whether the project already runs.
- [x] Establish target architecture and folder structure.
- [x] Write `PROJECT_ARCHITECTURE.md`, `DEVELOPMENT_ROADMAP.md`,
      `FEATURE_STATUS.md`, `API_DESIGN.md`.
- [x] Write the feature implementation checklist.

**Result:** Repository contained only `LICENSE`. Architecture established, plus a
runnable foundation scaffold: FastAPI app with env config, SQLAlchemy session,
base-model mixins, Alembic wiring and health endpoints; Vite/React/TS/Tailwind
frontend with a typed API client. Backend tests pass (5/5), Alembic upgrade
succeeds, health/ready endpoints respond, and the frontend production build
passes. Domain modules (auth, calendar, tasks, AI, …) are not implemented yet.

## Stage 1 — Project foundation and professional UI

- [ ] Design tokens, theme system (light/dark), Tailwind configuration.
- [ ] Public landing page: header, hero, features, product overview, pricing
      information (no invented prices), FAQ, footer.
- [ ] Auth UI: login and registration pages.
- [ ] Dashboard shell: collapsible sidebar, top navigation, profile menu.
- [ ] Global search interface, notification interface, theme switcher, mobile nav.
- [ ] Reusable UI kit: buttons, inputs, selects, modals, dropdowns, tables,
      cards, badges, tooltips, toasts, loaders, empty/error states, confirm dialogs.
- [ ] All 17 sidebar modules route to a real page or a clearly labelled
      unfinished-module page.
- [ ] Responsive on desktop, tablet, mobile; frontend build passes.

## Stage 2 — Backend, database, authentication and authorization

- [ ] FastAPI app, config, database, SQLAlchemy base, Alembic migrations.
- [ ] Registration, login, logout, password hashing, sessions, password reset.
- [ ] Profile management, user settings.
- [ ] Role-based authorization: FOUNDER, EXECUTIVE_ASSISTANT, TEAM_MEMBER.
- [ ] Permission checks on every protected resource.
- [ ] Rate limiting, secure cookies, audit logs, no secrets in logs.
- [ ] Tests: registration, login, logout, invalid credentials, role permissions.
- [ ] Connect auth UI to backend.

## Stage 3 — Dashboard, calendar and task management

- [ ] Founder dashboard with real DB data and quick actions.
- [ ] Calendar: day/week/month, CRUD, recurrence, attendees, locations, links,
      reminders, change history, Asia/Kolkata default, conflict detection.
- [ ] Task manager: CRUD, owners, deadlines, priorities, subtasks, comments,
      attachments, status, search/filter, history, recurring tasks, views.
- [ ] Tests: CRUD, deadline math, conflicts, authorization.

## Stage 4 — Meeting assistant and stakeholder management

- [ ] Agenda generator, meeting notes (text/paste/transcript upload), search.
- [ ] AI summary extraction with approval-before-task-conversion, task linking.
- [ ] Export meeting records to DOCX, PDF, Excel.
- [ ] Stakeholder CRUD, categories, projects, notes, requests, owners,
      deadlines, communications, pending responses, activity timeline.
- [ ] Founder-attention view; role-protected persistence.

## Stage 5 — Email assistant and document studio

- [ ] Email generation with six tones, proofread, grammar, tone improvement,
      rewrite, summarize, subject lines, follow-ups, reminders, invitations,
      rescheduling, escalation, templates, draft history.
- [ ] Confirmation before any send; Gmail/Outlook optional.
- [ ] Document studio: nine document types, AI drafting, rewriting, grammar,
      formatting, templates, editing, preview, save, version history.
- [ ] Real DOCX and PDF export; preserve uploaded originals.

## Stage 6 — Excel manager and research assistant

- [ ] Excel/CSV upload, preview, tracker creation, editing, search, filter,
      sort, validation, overdue highlighting, summaries, charts, Excel export.
- [ ] Eight tracker templates with standard fields.
- [ ] Research assistant: seven categories, configurable depth/sources/format,
      structured report, real sources with working links, no fabricated citations,
      verification status, saved history, editing and export.
- [ ] Clear "live research unavailable" state when no provider is configured.

## Stage 7 — Presentation builder, reporting and global search

- [ ] PowerPoint generation (python-pptx): title, agenda, content, findings,
      recommendations, conclusion; editable slides, templates, charts, tables,
      preview, PPTX export; no invented statistics.
- [ ] Reports: seven report types, summary cards, tables, charts, filters,
      Excel/PDF/Word export, all from real data.
- [ ] Global search across tasks, meetings, stakeholders, documents, research,
      notes, requests; suggestions, filters, categorized results, navigation,
      permission-aware.

## Stage 8 — Central AI assistant and AI infrastructure

Status: implementation complete except live research and the real-model test. Checked against the code on 2026-12-31.

- [~] Provider architecture (Ollama primary, optional external), model settings.
      Done: Ollama adapter with timeouts; "none" provider; in-app model settings for the founder (provider, model name,
      Ollama address, timeout), saved to the database and validated. Not done: external (OpenAI) adapter, which reports "not built yet".
- [~] Prompt templates, structured outputs, tool argument validation.
      Done: structured JSON validation for every model answer; proposal payloads validated by schema.
      Partial: prompts are inline strings in each service, not a shared template system.
- [~] Authorized data retrieval, summaries, generation, calendar/task/research/meeting assistance, founder briefings.
      Done: permission-checked retrieval; meeting summary drafts (reviewed before use); email wording suggestions;
      founder briefing; task and calendar suggestions (proposals only); research report summary.
      Not done: live research (still reports unavailable).
- [x] Confirmation for sensitive actions, action logging, unavailable-model and timeout handling, no unrestricted DB queries, no invented records.
      Done: two confirmable actions (task.create, calendar.create_event), 24-hour expiry; action log without prompt text;
      unavailable and timeout reporting; no free-form queries; figure guard on wording, briefing and research summary.
- [x] AI settings page with connection status and setup instructions.
      Done: status card with setup steps and editable model settings in Settings.
- [x] Application remains functional when Ollama is down.
      Tested: REST endpoints work with the model unreachable; browser checks of the dashboard, email editor and settings.

Still open: live research (needs a configured research source); the real-model test against a local Ollama (to be run by the user).


## Stage 9 — Automation engine, notifications and approvals

Status: done. All four parts are complete. Seeded approval 1 is recorded as approved with no target and was not changed.

- [x] APScheduler workflows: daily briefing, deadline reminders, meeting follow-up,
      stakeholder follow-up, weekly report, meeting change alerts.
      Done: all six run on APScheduler (UTC), read real records only and create notifications with period keys.
- [x] Enable/disable/configure triggers and preferences, execution history,
      failure review, retry, duplicate prevention.
      Done: enable/disable, time of day, run now, run history with failure reasons, retry of failed runs,
      overlap refusal, duplicate prevention, per-user switches for each workflow kind (Settings).
- [x] In-app notifications: bell, unread count, history, mark read, priorities,
      preferences, deep links.
      Done: stored notifications per user (recipient-only), unread count, bell with live list, mark read / mark all read,
      priorities (urgent first, "high and urgent" filter), duplicate prevention by key, in-app links only,
      per-user switches for each workflow kind (Settings). Email alerts are not part of the roadmap item and are not built.
- [x] Approval center: five approval types, submit/approve/reject/comment,
      history, status tracking, audit fields, role enforcement.
      Done: five types; submit needs approvals:submit; decide needs approvals:decide (founder); the founder may decide their own requests (confirmed by user);
      each request decided once; append-only history; audit log entries; requesters see only their own items.
      Done: approvals link to a meeting (meeting change) or document (release); approving applies the change
      in the same transaction, or nothing changes. Other types stay record-only by design.

## Stage 10 — Integration, testing, security and deployment

Status: in progress. Security, deployment and backup items started; end-to-end journeys and performance not started.

- [ ] End-to-end functional testing of all 20 core journeys plus edge cases.
- [~] Security review and remediation (hashing, sessions, RBAC, validation,
      uploads, limits, env, audit, exposure, DB access).
      Reviewed: bcrypt hashing, hashed opaque sessions, double-submit CSRF, permission checks, upload size limits.
      Fixed: production refuses debug mode and insecure cookies; API docs off in production; Docker context
      excludes .env, databases and virtualenvs; nginx security headers; dead scheduler settings removed.
      Checked: every API route refuses anonymous callers (test covers all routes, with a valid CSRF token).
      Open: role-based sweep for team members on each route, dependency audit, CSP for the frontend, rate limit behind a proxy.
- [ ] Performance review (requests, queries, large files, rendering, responsive).
- [~] Dockerfile, Compose, env template, migrations, README, Windows install,
      local dev, self-hosted deployment, backup/recovery.
      Done: README production checklist, backup script (`make backup`, verified) and restore steps, Windows steps.
      Not verified: Docker images and nginx config (no Docker here), Windows install.
- [~] Clean-environment startup verification.
      Done on Linux: fresh clone, pinned requirements, migrations to head, `alembic check` clean, server starts with the
      env template and health returns ok. Not done: frontend clean install and Compose.

## Final — Independent product review

- [ ] Review as founder, executive assistant, and team member.
- [ ] Prioritized defect report; fix without removing working features.
- [ ] Retest affected workflows; final verification report.

## Sequencing rationale

Foundation (1–2) must exist before any operational module, because every module
depends on the shell, the API client, and authentication. Operational modules
(3–7) build the data that the AI (8), automation (9) and reporting consume.
Integration and security (10) come last because they validate everything.
