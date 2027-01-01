# Founderos AI — UI/UX Audit

**Audit date:** 2027-01-01  
**Repository:** `keyzen44/founderos-ai`  
**Baseline:** `main` at `6de438488433bba130ea23b25788ab7cb5b0f61d`  
**Scope:** Frontend source inspection; no application runtime or browser session was available during this audit.

## Executive summary

The frontend already has a useful foundation: React + TypeScript, Tailwind, a shared application shell, a single navigation registry, light/dark theme support, reusable UI primitives, a mobile navigation drawer, and dashboard loading/error/empty states.

The highest-value improvements are not a wholesale visual rewrite. They are to strengthen accessibility, make navigation easier to scan, give the application more deliberate responsive behaviour, and improve the dashboard's information hierarchy. Existing patterns should be extended rather than replaced.

## Findings

| ID | Priority | Finding | Evidence / user impact | Recommended action |
|---|---|---|---|---|
| UX-01 | Critical | Global focus styling is explicitly removed | `styles/index.css` sets `:focus-visible { outline: none; }`. Components with their own ring styles compensate, but controls without explicit focus treatment can become difficult to operate by keyboard. | Replace the global reset with a consistent accessible focus ring token. Audit every interactive component. |
| UX-02 | High | Mobile navigation dialog needs a complete focus-management review | `MobileNav.tsx` uses `role="dialog"` and `aria-modal="true"`, focuses the panel and supports Escape, but no focus trap or focus restoration is visible. | Trap focus inside the open drawer, restore focus to the menu trigger on close, and test keyboard navigation. |
| UX-03 | High | Navigation is a long, flat list | `navigation.ts` defines 16 modules and `NavList.tsx` renders them in one list. Users must scan a long list to find related work areas. | Group modules into meaningful sections (e.g. Overview, Work, Intelligence, Administration) while preserving all route keys and permission behaviour. |
| UX-04 | High | Desktop content width may constrain data-heavy screens | `AppLayout.tsx` constrains all authenticated page content to `max-w-6xl`. Tables, reports and dashboards may not use wide screens efficiently. | Use responsive page-width variants: standard reading width for forms, wider containers for dashboards, tables and reports. |
| UX-05 | High | Dashboard has many competing content blocks | `DashboardPage.tsx` presents five metrics, attention alerts, meetings, approvals, assistant requests, suggestions, briefing, priority tasks, overdue tasks, upcoming events and activity. | Establish a stronger priority order: urgent attention, key metrics, today's schedule and priority work. De-emphasise secondary information. |
| UX-06 | High | Placeholder modules need clearer product-state communication | `App.tsx` routes unimplemented modules to `ModulePlaceholder`; navigation labels them “Soon”. AI Assistant and Notifications are currently marked unimplemented in `navigation.ts`. | Make unavailable capabilities explicit on the page, explain what is available today, and avoid implying that a disabled module is operational. |
| UX-07 | Medium | Navigation groups and item metadata are not used to aid scanning | The navigation registry contains stage, summary and capabilities, but the sidebar only displays label, icon and a “Soon” marker. | Consider grouping and concise descriptions where they improve discoverability; avoid adding clutter to every item. |
| UX-08 | Medium | Header actions compete for limited mobile width | `Topbar.tsx` places global search, theme, notifications and profile controls in one horizontal row. | Test at narrow widths; define a compact search treatment and ensure controls remain reachable without overlap. |
| UX-09 | Medium | Design tokens are only partially centralised | Tailwind config defines the navy palette, shadows, radius and animations, while many component classes contain direct colour and spacing values. | Introduce documented semantic tokens for surfaces, text, borders, focus, status and spacing; migrate incrementally. |
| UX-10 | Medium | Reduced-motion support exists, but motion behaviour needs component-level verification | Global CSS respects `prefers-reduced-motion`; the mobile drawer and other components use animation utility classes. | Verify transitions, drawer behaviour and loading animation under reduced-motion settings. |
| UX-11 | Medium | Mobile dialog backdrop is clickable but interaction semantics need validation | The backdrop is a clickable `div`; the drawer has dialog semantics. | Use a semantically appropriate close control and test outside-click, Escape, focus order and touch behaviour. |
| UX-12 | Medium | Frontend quality scripts do not provide a dedicated lint check | `frontend/package.json` maps `lint` to TypeScript compilation; no ESLint or browser E2E script is defined there. | Add linting and browser-level test tooling only after checking existing dependencies and CI conventions. |
| UX-13 | Medium | Dashboard briefing failure is rendered as ordinary text | The briefing section displays a failure message but does not expose a retry action in the visible component. | Add a local retry affordance or a clearly scoped refresh action, without blocking the rest of the dashboard. |
| UX-14 | Medium | Dashboard greeting uses browser-local time while its content is labelled with the data timezone | `greeting(new Date())` uses the browser timezone; the page description uses `data.timezone`. | Align greeting and date language with the account/dashboard timezone to avoid inconsistent day-part messaging. |

## Strengths to preserve

- Shared `AppLayout`, `Sidebar`, `Topbar` and `MobileNav` architecture.
- Single navigation source of truth in `lib/navigation.ts`.
- Existing light/dark theme support.
- Existing reusable UI primitives and Tailwind-based styling.
- Skip-to-content link in the authenticated application shell.
- Dashboard loading, error and empty-state components.
- Existing permission-aware dashboard actions.
- Current routes, API clients and feature behaviour.

## Recommended design direction

**Positioning:** Calm, focused, premium-feeling executive workspace. The interface should help a founder identify what needs attention and act quickly, rather than feel like a generic admin template.

**Visual language:**
- Retain the existing navy/indigo identity; refine it rather than introducing a completely new palette.
- Use semantic surface, text, border and status tokens.
- Keep typography restrained and highly legible.
- Use consistent card density and spacing.
- Reserve strong accent colour for primary actions and meaningful state.
- Prefer subtle borders and restrained shadows over heavy decoration.
- Use clear page titles, concise descriptions and predictable action placement.

**Information architecture proposal:**
1. Overview — Dashboard
2. Work — Tasks, Calendar, Meetings, Stakeholders, Email, Documents, Excel
3. Intelligence — Research, Presentations, AI Assistant, Reports
4. Operations — Approvals, Automations, Notifications
5. Administration — Settings

Do not hide or delete routes. Grouping is a navigation presentation change only.

## Implementation sequence

### Phase 2 — Design foundation
1. Define semantic design tokens and document them.
2. Restore a consistent global keyboard focus treatment.
3. Standardise shared buttons, fields, cards, badges, alerts and states.
4. Add page-width variants without changing page functionality.

### Phase 3 — Application shell
1. Group navigation with accessible section labels.
2. Complete mobile drawer focus management.
3. Improve topbar behaviour at narrow widths.
4. Preserve collapsed sidebar behaviour and local preference.

### Phase 4 — Dashboard
1. Reorder content by urgency and frequency.
2. Make the key metrics easier to scan.
3. Improve briefing failure recovery.
4. Align date/time presentation to the dashboard timezone.

### Phase 5 — Feature-by-feature polish
Apply the shared system to existing pages. Do not introduce placeholder data or alter API contracts.

### Phase 6 — Verification
Run TypeScript, unit tests and production build. Add browser-level checks for keyboard navigation, mobile drawer, responsive overflow, dark mode and primary user journeys.

## Verification status and limitations

- Source inspection completed for the application shell, navigation registry, dashboard, global stylesheet, Tailwind configuration and frontend package scripts.
- No source files have been modified in this phase.
- No browser session, screenshot review, runtime test, accessibility scan or viewport test was performed.
- Findings are source-backed review items; runtime impact must be confirmed during implementation and QA.
