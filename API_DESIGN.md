# FounderOS AI — API Design

Base URL: `/api/v1`. All endpoints return JSON. Errors use a consistent envelope.
Authentication uses an HTTP-only session cookie plus a double-submit CSRF token for
state-changing requests.

## 1. Conventions

### Authentication

| Header | Value |
| --- | --- |
| `Cookie` | `founderos_session=<token>` (set by the server) |
| `X-CSRF-Token` | value returned by `GET /api/v1/auth/csrf` |

### Standard envelopes

Success (single):

```json
{ "data": { "id": 1, "title": "Board sync" } }
```

Success (list):

```json
{ "data": [ ... ], "meta": { "total": 42, "page": 1, "page_size": 25 } }
```

Error:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [{ "field": "email", "issue": "invalid email" }]
  }
}
```

### Status codes

| Code | Meaning |
| --- | --- |
| 200 | OK |
| 201 | Created |
| 204 | No content (delete) |
| 400 | Validation error |
| 401 | Not authenticated |
| 403 | Authenticated but not permitted |
| 404 | Not found or not visible to caller |
| 409 | Conflict (duplicate, calendar clash, invalid state transition) |
| 422 | Schema validation error |
| 429 | Rate limited |
| 502 | Upstream AI/integration failure |
| 503 | Feature unavailable (e.g. Ollama down, research not configured) |

### Pagination & filtering

`?page=1&page_size=25&q=&sort=-deadline&status=open`

List responses always include `meta.total`. Unknown filter values are ignored;
invalid ones return 422.

## 2. Auth and users

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| GET | `/auth/csrf` | public | Issue CSRF token |
| POST | `/auth/register` | public | Create account (first user may become FOUNDER) |
| POST | `/auth/login` | public | Authenticate, set session cookie |
| POST | `/auth/logout` | authenticated | Invalidate session |
| POST | `/auth/password-reset-request` | public | Request reset token |
| POST | `/auth/password-reset` | public (token) | Set new password |
| GET | `/auth/me` | authenticated | Current user + role + permissions |
| PATCH | `/users/me` | authenticated | Update profile |
| PUT | `/users/me/password` | authenticated | Change password |
| GET/PUT | `/users/me/settings` | authenticated | User settings |
| GET | `/users` | `users:read` | List users |
| PATCH | `/users/{id}/role` | `roles:manage` | Change role |

### Implemented behaviour (Stage 2)

- Errors use the standard envelope. Codes used by auth: `VALIDATION_ERROR` (422, with `details[].field`), `INVALID_CREDENTIALS` (401, generic message), `ACCOUNT_LOCKED` (423), `ACCOUNT_DISABLED` (403), `NOT_AUTHENTICATED` (401), `SESSION_EXPIRED` (401), `CSRF_FAILED` (403), `PERMISSION_DENIED` (403), `INVALID_RESET_TOKEN` (400), `INVALID_CURRENT_PASSWORD` (400), `SELF_ROLE_CHANGE` (400), `RATE_LIMITED` (429).
- CSRF: call `GET /auth/csrf` first. Every unsafe method must send header `X-CSRF-Token` equal to the `founderos_csrf` cookie.
- Sessions are server-side and stored as hashes. The cookie is HttpOnly. Idle timeout is 720 minutes and the absolute limit is 168 hours.
- Lockout: 5 failed sign-ins lock the account for 15 minutes. Auth endpoints are limited to 10 requests per 60 seconds per client IP. `X-Forwarded-For` is ignored.
- Registration: the first account becomes FOUNDER; later sign-ups become TEAM_MEMBER. The request cannot choose a role.
- Password reset request always returns 202 with the same message. Its body includes `delivery` (`not_configured` until email exists). `reset_token` appears only when `AUTH_EXPOSE_RESET_TOKEN=true`.
- Password reset confirmation revokes all sessions. A password change keeps the current session and ends the others.

## 3. Dashboard

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/dashboard` | authenticated (scoped) |
| GET | `/dashboard/briefing` | authenticated |

Returns today's meetings, upcoming appointments, priority tasks, pending approvals,
overdue tasks, stakeholder requests, recent activity, deadlines, attention items,
and an AI briefing (or an explicit `briefing_unavailable` reason).

## 4. Calendar and meetings

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/calendar/events` | authenticated |
| POST | `/meetings` | `meetings:create` |
| GET | `/meetings/{id}` | `meetings:read` (scoped) |
| PATCH | `/meetings/{id}` | `meetings:update` (scoped) |
| DELETE | `/meetings/{id}` | `meetings:delete` (scoped) |
| POST | `/meetings/{id}/reschedule` | `meetings:update` |
| GET | `/meetings/{id}/history` | `meetings:read` |
| POST | `/meetings/{id}/agenda:generate` | `meetings:update` |
| POST | `/meetings/{id}/notes` | `meetings:update` |
| GET | `/meetings/{id}/notes` | `meetings:read` |
| POST | `/meetings/{id}/summary` | `meetings:update` |
| POST | `/meetings/{id}/action-items/{item_id}/approve` | `tasks:create` |
| GET | `/meetings/{id}/export` | `meetings:read` (`?format=docx\|pdf\|xlsx`) |

Conflict detection: creating/updating returns **409** with conflicting event ids
when `check_conflicts=true` (default) and the caller has not confirmed override.

## 5. Tasks

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/tasks` (`?view=my\|founder\|team\|today\|upcoming\|overdue\|completed`) | authenticated |
| POST | `/tasks` | `tasks:create` |
| GET | `/tasks/{id}` | `tasks:read` (scoped) |
| PATCH | `/tasks/{id}` | `tasks:update` (scoped) |
| DELETE | `/tasks/{id}` | `tasks:delete` (scoped) |
| POST | `/tasks/{id}/subtasks` | `tasks:update` |
| POST | `/tasks/{id}/comments` | `tasks:read` |
| POST | `/tasks/{id}/attachments` | `tasks:update` |
| GET | `/tasks/{id}/history` | `tasks:read` |

Priorities: `critical`, `high`, `medium`, `low`.
Statuses: `not_started`, `in_progress`, `waiting`, `blocked`, `completed`, `cancelled`.

## 6. Stakeholders

| Method | Path | Permission |
| --- | --- | --- |
| GET/POST | `/stakeholders` | `stakeholders:read` / `stakeholders:create` |
| GET/PATCH/DELETE | `/stakeholders/{id}` | scoped |
| GET/POST | `/stakeholders/{id}/requests` | `requests:read` / `requests:create` |
| PATCH | `/stakeholders/{id}/requests/{rid}` | `requests:update` |
| POST | `/stakeholders/{id}/communications` | `stakeholders:update` |
| GET | `/stakeholders/{id}/timeline` | `stakeholders:read` |
| GET | `/stakeholders/attention` | `stakeholders:read` |

Request statuses: `new`, `in_progress`, `waiting_for_response`,
`awaiting_founder_approval`, `completed`, `cancelled`.

## 7. Email assistant

| Method | Path | Permission |
| --- | --- | --- |
| POST | `/emails/generate` | `email:generate` |
| POST | `/emails/proofread` | `email:generate` |
| POST | `/emails/improve` | `email:generate` |
| POST | `/emails/summarize` | `email:generate` |
| POST | `/emails/subject-lines` | `email:generate` |
| GET/POST | `/emails/drafts` | authenticated |
| GET/PATCH/DELETE | `/emails/drafts/{id}` | owner |
| GET/POST | `/emails/templates` | `templates:read` / `templates:manage` |

No send endpoint exists by default. Sending requires an explicit confirmation
endpoint that is only enabled when an SMTP integration is configured.

## 8. Document studio

| Method | Path | Permission |
| --- | --- | --- |
| GET/POST | `/documents` | `documents:read` / `documents:create` |
| GET/PATCH/DELETE | `/documents/{id}` | scoped |
| GET | `/documents/{id}/versions` | `documents:read` |
| POST | `/documents/{id}/versions` | `documents:update` |
| POST | `/documents/{id}/generate` | `documents:update` |
| GET | `/documents/{id}/export` (`?format=docx\|pdf`) | `documents:read` |
| GET | `/documents/templates` | `documents:read` |

## 9. Excel manager

| Method | Path | Permission |
| --- | --- | --- |
| GET/POST | `/spreadsheets` | `spreadsheets:read` / `spreadsheets:create` |
| GET/PATCH/DELETE | `/spreadsheets/{id}` | scoped |
| GET | `/spreadsheets/{id}/rows` | `spreadsheets:read` |
| POST | `/spreadsheets/{id}/rows` | `spreadsheets:update` |
| POST | `/spreadsheets/{id}/upload` | `spreadsheets:create` |
| GET | `/spreadsheets/{id}/summary` | `spreadsheets:read` |
| GET | `/spreadsheets/{id}/export` | `spreadsheets:read` |
| GET | `/spreadsheets/templates` | authenticated |

## 10. Research assistant

| Method | Path | Permission |
| --- | --- | --- |
| GET/POST | `/research` | `research:read` / `research:create` |
| GET/PATCH/DELETE | `/research/{id}` | owner/scoped |
| POST | `/research/{id}/export` (`?format=md\|docx\|pdf`) | `research:read` |
| GET | `/research/categories` | authenticated |

If no provider is configured, `POST /research` returns **503** with
`code=RESEARCH_UNAVAILABLE` and a human-readable explanation.

## 11. Presentations

| Method | Path | Permission |
| --- | --- | --- |
| GET/POST | `/presentations` | `presentations:read` / `presentations:create` |
| GET/PATCH/DELETE | `/presentations/{id}` | scoped |
| POST | `/presentations/{id}/generate` | `presentations:update` |
| GET | `/presentations/{id}/export` (PPTX) | `presentations:read` |
| GET | `/presentations/templates` | authenticated |

## 12. Reports

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/reports/{type}` (`?from&to&owner&status&priority&department`) | `reports:read` |
| GET | `/reports/{type}/export` (`?format=xlsx\|pdf\|docx`) | `reports:read` |

Types: `daily_activity`, `weekly_founder`, `monthly_task`, `meeting_summary`,
`stakeholder_requests`, `pending_approvals`, `deadline_performance`.

## 13. Global search

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/search?q=&type=&page=` | authenticated |
| GET | `/search/suggestions?q=` | authenticated |

Results are grouped by entity type and filtered by the caller's permissions. Each
result carries a deep link.

## 14. Notifications

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/notifications` | authenticated |
| GET | `/notifications/unread-count` | authenticated |
| POST | `/notifications/{id}/read` | owner |
| POST | `/notifications/read-all` | authenticated |
| GET/PUT | `/notifications/preferences` | authenticated |

## 15. Approvals

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/approvals` (`?status=pending\|approved\|rejected`) | authenticated |
| POST | `/approvals` | `approvals:create` |
| GET | `/approvals/{id}` | participant/scoped |
| POST | `/approvals/{id}/decision` | `approvals:decide` |
| POST | `/approvals/{id}/comments` | participant |
| GET | `/approvals/{id}/history` | participant |

Approval types: `meeting_change`, `communication`, `stakeholder_request`,
`ai_action`, `document`.

## 16. Automations

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/automations` | `automations:read` |
| PATCH | `/automations/{id}` | `automations:manage` |
| GET | `/automations/{id}/executions` | `automations:read` |
| POST | `/automations/{id}/run` | `automations:manage` |
| POST | `/automations/executions/{eid}/retry` | `automations:manage` |
| GET/PUT | `/automations/preferences` | authenticated |

## 17. AI assistant

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/ai/models` | authenticated |
| GET/PUT | `/ai/settings` | `ai:configure` |
| GET | `/ai/status` | authenticated |
| GET | `/ai/conversations` | authenticated |
| POST | `/ai/chat` | `ai:use` |
| POST | `/ai/proposals/{token}:confirm` | `ai:use` |

`POST /ai/chat` returns either a text answer or a **proposal** (structured tool
call). Proposals must be confirmed through the normal REST endpoint using the
proposal token; sensitive tools require confirmation. Errors distinguish
`AI_UNAVAILABLE`, `AI_TIMEOUT`, and `AI_REFUSED`.

## 18. Settings and misc

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/settings` | authenticated |
| GET | `/audit-logs` | `audit:read` |
| GET | `/health` | public |

## 19. Cross-cutting requirements

- Every protected endpoint performs a server-side permission check; ownership is
  verified in the service layer.
- List endpoints are scoped to records the caller may see.
- Mutating endpoints write an audit log entry.
- File uploads are validated for type and size and stored outside the web root.
- AI-generated content is never persisted as a record without confirmation.
- No endpoint returns a fabricated success response.
