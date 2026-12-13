# StockPilot roadmap

## 1. Project foundation — live account verification pending

Verified locally on December 12, 2026.

- [x] Next.js development server and production build. ESLint and strict TypeScript passed. The frontend lockfile is committed and CI specifies npm ci.
- [x] Dark, light and system theme selection and persistence, reduced motion, responsive public pages, protected dashboard redirects, account menu, mobile drawer and keyboard navigation.
- [x] Fourteen Playwright tests across the production public pages and isolated local Auth provider. Covers registration, confirmation, login, refresh, logout, recovery, validation, invalid links and service refresh.
- [x] Read-only hosted Supabase settings and public signing metadata. Email signup and confirmation enabled, ES256 advertised. Missing configuration fails closed. No real emails sent.
- [x] Thirty pytest tests with Python 3.12 in Docker, including signature, issuer, expiration, audience, configuration, CORS, readiness and error handling.
- [x] Compose build and startup, FastAPI Swagger, browser requests to live health and readiness, SQLAlchemy session, and HTTP 503 with unreachable PostgreSQL.
- [x] Alembic upgrade to 0001_baseline and schema check on existing and fresh PostgreSQL 17 databases. No business tables added.
- [x] Phase 1 product, architecture, design, workflow and setup instructions.
- [ ] Verify real Supabase signup, confirmation, login, email recovery, reset and logout with an authorized test inbox. Live account operations were excluded from this run.
- [ ] Observe GitHub Actions on a hosted runner. The workflow is configured locally.
- [ ] Revisit the ESLint 9 deprecation when the React and import plugins support a compatible major release.

## 2. Premium design system and reusable component library

### 2.1 Premium design foundation — verified December 13, 2026

- [x] Centralized theme, typography, chart, spacing, radius, shadow and motion tokens in Tailwind v4. Applied them to the existing home, account and dashboard layouts.
- [x] Verified dark, light and system preferences in Chrome, including initial canvas color, keyboard selection, persistence and reduced motion. Observed no hydration errors.
- [x] Checked home, login and dashboard widths from 320px through 1440px in both palettes. Confirmed the mobile drawer fits at 320px. Measured key text, focus and input contrast on canvas, card and elevated backgrounds.
- [x] ESLint, strict TypeScript, production build, 14 Playwright tests and 30 offline pytest tests passed.

### 2.2 Reusable premium UI components — verified December 13, 2026

- [x] Shared buttons, labeled native form controls, cards, status badges, overlays, tabs, tooltips, progress, alerts, toasts and skeletons use the Phase 2.1 tokens. Integrated them into the existing landing, account and dashboard layouts.
- [x] Added page and section headings, metric and chart cards, and explicit loading, empty and error states. The protected overview retains its missing-data messages and service checks.
- [x] The [development showcase](docs/DESIGN.md#reusable-ui-components) at `/dev/components` uses labeled sample data. Verified a production HTTP 404 and checked the built browser assets for showcase code and styles.
- [x] Verified dark, light and system themes, reduced motion, keyboard navigation, overlay focus return, field validation and responsive layouts in Chrome. Checked the showcase at 320px, 768px and 1440px. Sampled active text contrast reached at least 5.29:1 in dark and 4.67:1 in light.
- [x] ESLint, strict TypeScript and the production build passed. All 23 Playwright tests passed across 8 production, 8 component and 7 local-provider account tests. All 30 offline pytest tests passed.

### 2.3 Animations and microinteractions — verified December 13, 2026

- [x] Added Motion 15.0.2, a reduced-motion provider, lazy tab layout features and [shared animation presets](docs/DESIGN.md#motion-and-microinteractions). Applied restrained entrances to page content and dashboard cards. The sidebar stays in place.
- [x] Verified keyboard focus during dialog and drawer transitions, toast dismissal, tab selection, theme changes, hover and press feedback, loading shimmer and reduced motion in Chrome. The development Motion Lab demonstrates locale-aware numerical updates. The protected overview retains its missing-data states.
- [x] Verified successful ESLint, strict TypeScript, production build and 28 Playwright tests (9 production, 12 component and 7 local-provider account tests). Covered rendering without JavaScript, hydration, responsive widths, production 404 and exclusion of showcase code and styles. Backend tests were outside this frontend-only change.
- [x] Compared Phase 2.2 and 2.3 production builds by summing individually gzipped files. Home HTML references increased from 178.16 to 178.44 KiB of JavaScript and 7.40 to 8.65 KiB of CSS. Across all emitted chunks, including deferred code, JavaScript increased from 212.09 to 241.18 KiB and CSS from 10.68 to 11.93 KiB. These estimates exclude fonts and HTML.

### 2.4 Sidebar and navigation refinement — verified December 13, 2026

- [x] Refined navigation spacing, group dividers, the orange active state, breadcrumb and mobile drawer. Preserved the existing destinations and planned-module indicators.
- [x] Verified server-rendered sidebar preference persistence, collapsed tooltips, mobile keyboard focus and drawer dismissal, dark and light themes, reduced motion and mobile widths down to 320px in Chrome.
- [x] ESLint, strict TypeScript and 10 targeted Playwright tests passed. The tests covered dashboard and account flows with the isolated local provider and the shared tooltip in the component showcase.

### 2.5A ECharts foundation — verified December 13, 2026

- [x] Added modular Apache ECharts 6.1.0 with reusable line, bar and donut charts, semantic theme tokens, summaries and keyboard-accessible tables. The development Chart Lab uses labeled sample data in ChartCards.
- [x] Verified chart rendering, dark, light and live system theme changes, resizing down to 320px, empty states, disposal and remounting in Chrome. The protected dashboard still shows its existing missing-data states.
- [x] ESLint, strict TypeScript, production build and all 33 frontend Playwright tests passed. Production returns 404 for the showcase, and the asset scan found neither Chart Lab nor ECharts runtime markers.
- [x] Compared individually gzipped production assets with Phase 2.4. Home JavaScript stayed at 178.44 KiB and total emitted JavaScript at 253.63 KiB. Home CSS rose from 8.65 to 8.74 KiB and total emitted CSS from 12.37 to 12.46 KiB.

Work stops at Phase 2.5A. The Phase 1 hosted verification items remain open.

## Later phases

3. Awwwards-inspired landing page
4. Interactive dashboard
5. Inventory management with authenticated workspace authorization
6. Data science pipeline and chronological feature preparation
7. Machine learning, rolling evaluation and model comparison
8. Forecasting integration
9. Smart recommendations and what-if simulator
10. Advanced features including alerts, datasets and model lab
11. Testing and deployment
