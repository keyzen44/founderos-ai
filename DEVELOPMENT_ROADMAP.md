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

Status: in progress. Checked against the code on 2026-12-31. Items marked partial are not complete.

- [~] Provider architecture (Ollama primary, optional external), model settings.
      Done: Ollama adapter with timeouts; "none" provider. Partial: external (OpenAI) has
      no adapter and reports "not built yet"; model settings are environment variables only, with no in-app editing.
- [~] Prompt templates, structured outputs, tool argument validation.
      Done: structured JSON validation for every model answer; proposal payloads validated by schema.
      Partial: prompts are inline strings in each service, not a shared template system.
- [~] Authorized data retrieval, summaries, generation, calendar/task/research/meeting assistance, founder briefings.
      Done: permission-checked retrieval (tasks, meetings, stakeholder requests); meeting summary drafts;
      email wording suggestions; founder briefing (facts plus optional summary).
      Not done: calendar assistance, task assistance, research assistance (live research still reports unavailable).
- [~] Confirmation for sensitive actions, action logging, unavailable-model and timeout handling, no unrestricted DB queries, no invented records.
      Done: action log (no prompt text); unavailable and timeout reporting; no free-form queries; figure guard on
      wording and briefing. Partial: confirm-before-action covers one action only (task.create).
- [~] AI settings page with connection status and setup instructions.
      Done: status card with setup steps in Settings. Partial: read-only; not a dedicated page.
- [x] Application remains functional when Ollama is down.
      Tested: REST endpoints work with the model unreachable; browser check of the dashboard and email editor.

Still needed before Stage 8 is complete: a second confirmable action type (meeting action items or calendar changes),
assistant help for calendar, tasks and research, in-app model settings, and a real-model test against a local Ollama.


## Stage 9 — Automation engine, notifications and approvals

- [ ] APScheduler workflows: daily briefing, deadline reminders, meeting follow-up,
      stakeholder follow-up, weekly report, meeting change alerts.
- [ ] Enable/disable/configure triggers and preferences, execution history,
      failure review, retry, duplicate prevention.
- [ ] In-app notifications: bell, unread count, history, mark read, priorities,
      preferences, deep links.
- [ ] Approval center: five approval types, submit/approve/reject/comment,
      history, status tracking, audit fields, role enforcement.

## Stage 10 — Integration, testing, security and deployment

- [ ] End-to-end functional testing of all 20 core journeys plus edge cases.
- [ ] Security review and remediation (hashing, sessions, RBAC, validation,
      uploads, limits, env, audit, exposure, DB access).
- [ ] Performance review (requests, queries, large files, rendering, responsive).
- [ ] Dockerfile, Compose, env template, migrations, README, Windows install,
      local dev, self-hosted deployment, backup/recovery.
- [ ] Clean-environment startup verification.

## Final — Independent product review

- [ ] Review as founder, executive assistant, and team member.
- [ ] Prioritized defect report; fix without removing working features.
- [ ] Retest affected workflows; final verification report.

## Sequencing rationale

Foundation (1–2) must exist before any operational module, because every module
depends on the shell, the API client, and authentication. Operational modules
(3–7) build the data that the AI (8), automation (9) and reporting consume.
Integration and security (10) come last because they validate everything.
