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

### 2.5B Advanced data visualization — verified December 13, 2026

- [x] Added forecast charts with prediction bands and date ranges, demand and risk heatmaps, metric sparklines, actual-versus-predicted scatter plots, and horizontal rankings. The [Chart Lab](docs/DESIGN.md#advanced-charts) demonstrates all five with sample data and accessible tables.
- [x] ESLint, strict TypeScript, production build, five chart regressions, the protected dashboard missing-data regression, and the production showcase exclusion test passed in Chrome.
- [x] Compared individually gzipped production assets with Phase 2.5A. Home JavaScript and CSS remained at 178.44 KiB and 8.74 KiB. Total emitted JavaScript and CSS remained at 253.63 KiB and 12.46 KiB.

### 2.6A Advanced data table — verified December 13, 2026

- [x] Added the [shared data table](docs/DESIGN.md#advanced-data-tables) with search, column filters, sorting, row selection, pagination, column visibility, and a controlled query interface for future server-backed pages. The development lab uses sample inventory.
- [x] Strict TypeScript and the production build passed. ESLint exited successfully with one React Compiler warning for TanStack Table's hook. Four table tests, the protected dashboard regression, and the production showcase exclusion test passed in Chrome.
- [x] Compared individually gzipped assets with Phase 2.5B. Total emitted JavaScript stayed at 253.63 KiB. CSS increased from 12.46 to 12.47 KiB. The showcase returned HTTP 404, and the asset scan found no data table code or styles.

### 2.6B Advanced interactive controls — verified December 13, 2026

- [x] Added the [interactive controls](docs/DESIGN.md#interactive-controls) and development lab for command search, date ranges, local file selection, dropdown actions, sliders and confirmation. The dashboard palette routes to Overview and StockPilot home and marks planned modules as unavailable.
- [x] Strict TypeScript, production build and nine targeted Chrome tests passed. Tests covered keyboard and focus behavior, date and file validation, sliders, confirmation, theme compatibility, reduced motion, 320px layouts, and the production 404 and asset checks. ESLint exited successfully with the existing TanStack React Compiler warning.
- [x] Compared individually gzipped production assets with Phase 2.6A. Home JavaScript and CSS remained at 178.44 KiB and 8.74 KiB. Total emitted JavaScript rose from 253.63 to 255.22 KiB and CSS from 12.47 to 13.13 KiB.

### 2.7 Design system and accessibility audit — verified December 13, 2026

- [x] Audited the Phase 2 design system across the landing, authentication, protected dashboard and showcase pages. Verified the seven requested widths, theme states, keyboard operation and reduced motion. Fixed horizontal keyboard scrolling in WebKit, background accessibility in dropdown menus, and date range error associations.
- [x] ESLint exited successfully with the existing TanStack React Compiler warning. Strict TypeScript and the production build passed. All 50 Chromium regressions and 26 WebKit checks passed.
- [x] Ran scoped Chromium axe-core checks on page and overlay states and measured representative text, input and focus contrast. The production showcase returned HTTP 404, and its assets stayed excluded. Dashboards retained authentication, missing-data messages and planned-module indicators.
- [x] Compared individually gzipped production assets with Phase 2.6B. Total emitted JavaScript and CSS stayed at 255.22 KiB and 13.13 KiB.
- [ ] Firefox browser coverage remains open. The Playwright binary exits during profile initialization on macOS 27.2.1. Manual assistive technology verification also remains open. See the [audit notes](docs/DESIGN.md#phase-2-design-system-audit).

## 3. Landing page

### 3.1 Creative direction and page architecture — verified December 13, 2026

- [x] Reviewed the four references and the original landing page. Built the [editorial layout](docs/DESIGN.md#landing-page-direction) around the existing logo, isometric illustration, Geist fonts, theme controls and account actions.
- [x] Added the retail problem, planned ordering workflow, static diagram, capabilities roadmap, account access and footer. All section links resolve. Only implemented account routes have calls to action.
- [x] Reviewed [desktop and mobile screenshots](docs/DESIGN.md#landing-page-verification) in both palettes. Adjusted headline tracking, small-screen heading sizes and the closing stripe placement.
- [x] Strict TypeScript and production build passed. ESLint exited successfully with the existing TanStack warning. All 15 public tests passed in Chromium and all 15 passed in WebKit. Scoped Chromium axe checks found no violations in six sampled states.

### 3.2 Cinematic hero and illustration — verified December 13, 2026

- [x] Staggered the hero copy and five parcel rows. Added the selected parcel lift and float, connection and annotation reveals, refined lighting, grid and scroll cue. Preserved the original parcel geometry, navigation, copy and account links.
- [x] Verified desktop pointer movement, pause and resume, offscreen suspension, live reduced motion, the shorter touch entrance and JavaScript-free access. Reviewed [four hero captures](docs/DESIGN.md#cinematic-hero) in both themes. Corrected the headline timing and narrow desktop overflow at maximum pointer travel.
- [x] Strict TypeScript and the production build passed. ESLint exited successfully with the existing TanStack warning. All 18 production public tests passed in Chromium and all 18 passed in WebKit.
- [x] Compared individually gzipped home assets with Phase 3.1. JavaScript rose from 179.17 to 180.36 KiB and CSS from 10.19 to 10.95 KiB. No new dependencies.

### 3.3 Scroll-driven product story — verified December 13, 2026

- [x] Added GSAP 3.15.1 with ScrollTrigger and @gsap/react 2.1.2 for the [landing story](docs/DESIGN.md#scroll-driven-product-story). Matched the three planning layers to the ordered explanations and added restrained motion to the supporting sections. The hero remains independent.
- [x] Verified forward and reverse scrolling, anchor links, Back navigation, resizing, system theme changes, motion controls, reduced motion and script-free content. Reviewed the desktop and mobile renderings and saved full pages and all three stages in both themes.
- [x] ESLint completed with the existing TanStack warning. Strict TypeScript and the production build passed. All 24 public Playwright tests passed in Chromium and all 24 passed in WebKit.
- [x] Home HTML references increased from 180.36 to 181.91 KiB of gzipped JavaScript and 10.95 to 11.50 KiB of CSS. The separate 44.52 KiB story chunk loaded on motion-enabled home visits. Confirmed it was absent on fresh login, registration and reduced-motion home visits.

### 3.4 Interactive product demonstration — verified December 13, 2026

- [x] Added [See demand before it arrives](docs/DESIGN.md#interactive-product-demonstration) at `/#demo` between the workflow and capabilities. The selected parcel, demand chart, lead-time highlight, sliders and reorder explanation share one surface. The example is labeled as illustrative and runs locally.
- [x] Verified the 28 sample days, percentage and lead-time limits, fractional demand, zero floor, reset, keyboard and touch controls, themes, reduced motion, static fallback and data table. The default seven days total 100 units with a 28-unit reorder. The protected overview still uses its existing missing-data states.
- [x] Strict TypeScript and production build passed. ESLint completed with the existing TanStack warning. All 32 production tests passed in Chromium and all 32 passed in WebKit. Six focused shared chart and slider tests passed in Chromium. Saved [eight captures](docs/DESIGN.md#phase-34-verification) and checked the demo in each state with axe-core.
- [x] Home HTML links 188.32 KiB of gzipped JavaScript and 15.17 KiB of CSS. The demo defers 195.99 KiB of chart and tooltip code until approach or activation. Verified disposal and no chart requests on fresh sign-in or registration visits. No dependencies added.

### 3.5 Capabilities, closing CTA and footer — verified December 14, 2026

- [x] Built a [four-part illustrated roadmap](docs/DESIGN.md#capabilities-and-account-access) for inventory intelligence, demand forecasting, intelligent reorder suggestions and what-if scenario planning. All four remain explicitly planned and read-only.
- [x] Reused the selected parcel on a conveyor beside “What would you order next?” Linked account creation, sign-in and the existing sample demo. Grouped footer navigation by product and account, with a native return to the top.
- [x] Reviewed full-page desktop and mobile screenshots in both themes. Fixed overlapping artwork and checked keyboard navigation, script-free content, system theme changes, reduced motion, the workflow and the simulator down to 320px.
- [x] All 36 production Playwright checks passed in Chromium and all 36 passed in WebKit. Strict TypeScript and production build passed. ESLint exited successfully with the existing TanStack warning.
- [x] Home JavaScript stayed at 188.32 KiB gzipped. CSS increased from 15.17 to 15.83 KiB. The existing deferred JavaScript sizes held steady. No dependencies added.

### 3.6 Performance, accessibility and final landing polish — verified December 14, 2026

- [x] Closed Phase 3. The cinematic hero, scroll-driven workflow, forecast demonstration, illustrated roadmap, CTA and footer passed the final review. Captured the full desktop and mobile pages in both palettes.
- [x] Compared cold production builds with Lighthouse 13.8.0. The desktop and mobile performance medians stayed at 100. Startup requests fell from 24 to 15 on desktop and from 22 to 15 on mobile. See the [audit measurements](docs/DESIGN.md#final-landing-page-audit).
- [x] Deferred the story until scroll approach, disabled automatic landing link prefetch, and reduced the demo download from 195.99 to 169.58 KiB gzipped. Lead-time adjustments reuse the demand series.
- [x] Added home Open Graph metadata and noindex metadata to account and dashboard pages. Verified keyboard skip navigation, the labeled calculation button, theme switching, reduced motion, and JavaScript-free content. The development showcase returned 404 and the authenticated overview displayed its missing-data states.
- [x] The full Chromium frontend suite passed 75 checks, including 38 with the local test provider. WebKit passed 37 production checks. ESLint, strict TypeScript and the production build passed with the existing TanStack lint warning. The Firefox binary exited during profile initialization.
- [ ] Verify with screen readers and rerun performance and social-preview checks on the deployed site. Add deployment-dependent URLs and preview imagery when the canonical origin is known.

## 4. Interactive dashboard

### 4.1 Premium dashboard creative direction and layout — verified December 14, 2026

- [x] Built the [inventory overview](docs/DESIGN.md#inventory-overview) in the existing protected shell. Four metrics lead into demand intelligence, inventory health, stockout risk, replenishment and activity. Missing inputs stay explicit. Date range and filters remain disabled. Service checks still refresh independently of inventory data.
- [x] Added a [development-only populated preview](docs/DESIGN.md#dashboard-lab) with sample sales, stock levels and risk categories. Reviewed eight desktop and mobile screenshots in both palettes. Switched to horizontal risk bars so the five category labels fit at 320px.
- [x] Verified dashboard protection, sidebar persistence, account controls, keyboard navigation, command search, disabled planned routes, reduced motion and dark, light and system themes. The production showcase and its dashboard query returned 404. The asset scan found no Dashboard Lab content.
- [x] ESLint completed with the existing TanStack warning. Strict TypeScript and the production build passed. Chromium passed 37 production checks and 40 local-provider and component checks. WebKit passed 11 targeted checks. The existing offline Docker image passed 30 pytest checks.
- [x] Compared with Phase 3.6. Dashboard entry JavaScript stayed at 213.01 KiB gzipped. CSS increased from 11.99 to 13.19 KiB. No dependencies added.

### 4.2 Premium KPI cards and metrics architecture — verified December 14, 2026

- [x] Documented the four [KPI definitions and inputs](docs/DESIGN.md#kpi-definitions-and-comparisons). Added typed snapshots, exact and compact formatting, and safe period comparisons. Low stock excludes out-of-stock products.
- [x] Added keyboard and touch definitions, explicit error feedback, SVG sparklines, animated updates and comparison tones. The protected overview displays unavailable states. The Dashboard Lab shows labeled history, genuine sample zero and a missing observation.
- [x] Reviewed eight [updated captures](docs/DESIGN.md#phase-42-verification). Verified 320px layouts, themes and reduced motion. The production showcase and Dashboard Lab returned 404 and the asset scan found no fixture markers.
- [x] ESLint completed with the existing TanStack warning. Strict TypeScript and the production build passed. The full Chromium run passed 82 checks, and the targeted WebKit run passed 18. Ten sampled Chromium axe-core scans reported no violations.
- [x] Dashboard entry JavaScript increased by 1.56 KiB to 214.57 KiB gzipped. CSS increased by 0.17 KiB to 13.36 KiB. No dependencies added.

### 4.3 Interactive demand analytics and forecasting charts — verified December 14, 2026

- [x] Added [typed sales and forecast contracts](docs/DESIGN.md#demand-intelligence), separate reporting and forecast windows, filter-aware totals and observation coverage. Preserved genuine zeros and missing data.
- [x] Extended Dashboard Lab with illustrative forecasts, optional product bounds, date and product filters, interactive legends and loading, unavailable and error previews. The protected overview retains the parcel illustration and disabled controls.
- [x] ESLint, strict TypeScript and the production build passed with the existing TanStack warning. Chromium and WebKit passed 18 targeted checks each. Ten sampled Chromium axe scans found no violations. Reviewed desktop and mobile captures in both themes.
- [x] Verified the showcase returned 404 with and without the lab query. Dashboard JS and CSS stayed at 214.57 and 13.36 KiB gzipped. No dependencies added.

### 4.4 Inventory health and stockout risk

- [x] Added [stock counts, percentage shares and risk assessment coverage](docs/DESIGN.md#inventory-health-and-stockout-risk). Kept unknown stock, empty catalogs and unavailable data distinct.
- [x] Verified four labeled Lab states and the protected dashboard's unavailable states. The production showcase returned 404 and its assets contained no sample inventory or risk fixtures.
- [x] ESLint passed with the existing TanStack warning. Strict TypeScript, production build and eight targeted checks per browser passed across Chromium and WebKit after the tooltip test was stabilized.
- [x] Dashboard JavaScript held at 214.57 KiB gzipped. Dashboard CSS grew from 13.36 to 13.41 KiB. No dependencies added.

### 4.5 Replenishment insights and inventory activity

- [x] Added typed recommendation evidence, keyboard-operable disclosures and a signed movement list with timestamps and references. The protected dashboard retains unavailable states. The Lab previews recommendation states and filters illustrative movements.
- [x] ESLint, strict TypeScript, production build and four targeted checks each in Chromium and WebKit passed. Verified 320px layouts, system themes, reduced motion and production showcase exclusion. Corrected a WebKit timestamp hydration mismatch.
- [x] Dashboard JavaScript held at 214.57 KiB gzipped and CSS grew from 13.41 to 13.68 KiB. No dependencies added. See the [operations notes](docs/DESIGN.md#replenishment-insights-and-inventory-activity).

### 4.6 Final dashboard integration and verification

- [x] Reviewed all six dashboard areas and documented the [Phase 5 contract handoff](docs/DESIGN.md#phase-4-closeout-and-phase-5-handoff).
- [x] Corrected the service status so a failed API readiness probe leaves PostgreSQL connectivity unverified. Verified service recovery independently of the workspace's missing-data state.
- [x] ESLint, strict TypeScript, production build and Git diff checks passed. Chromium passed all 91 checks in the full frontend run. WebKit passed 18 representative checks. Six scoped axe scans found no violations.
- [x] Production returned 404 for the showcase and lab query and excluded their fixtures. Dashboard JavaScript grew by 0.03 KiB gzipped and CSS was unchanged.

Phase 4 is closed. Hosted account checks, Firefox coverage and manual screen-reader verification remain open.

## 5. Inventory management

### 5.1 PostgreSQL inventory database foundation

- [x] Added workspace ownership, categories, products, one balance per product and stock movements in [revision 0002_inventory](backend/migrations/versions/0002_inventory.py). Composite keys restrict category, product and actor references to the same workspace.
- [x] Verified PostgreSQL 17.12 connectivity before applying the additive migration to the existing local Compose database. Upgraded from `0001_baseline`, found no Alembic model drift and confirmed API readiness with empty inventory tables.
- [x] Verified a fresh upgrade and a disposable downgrade/re-upgrade. The migration test preserved an unrelated existing record. All 37 backend tests passed, including seven PostgreSQL integration tests. The CI backend job enables those tests against its isolated PostgreSQL service.
- [x] Documented [schema, authorization and ledger requirements](docs/INVENTORY_DATABASE.md), including integer base quantities, exact decimal costs, restrictive deletes and the dashboard data mapping.

### 5.2 Authenticated product and category APIs

- [x] Added idempotent workspace provisioning from the verified Supabase subject and scoped [catalog endpoints](docs/INVENTORY_API.md) for category CRUD and product create, edit, archive and restore.
- [x] Added validated search, filtering, sorting and pagination. Preserved exact decimal costs, missing balances and inventory history. Catalog writes roll back on failure, and errors expose only a safe detail.
- [x] Passed all 49 backend tests with real isolated PostgreSQL, including concurrent ownership provisioning, uniqueness races, cross-workspace denial and rollback. Auth tests used locally signed tokens and a test JWKS.
- [x] Verified Alembic consistency at `0002_inventory`, Compose configuration, readiness and the new OpenAPI routes. Confirmed a 401 for the unauthenticated catalog over loopback HTTP. Python compilation and Git diff checks passed.

### 5.3 Functional inventory management frontend

- [x] Added the protected `/dashboard/inventory` workspace to desktop and mobile navigation and the command palette. Reused TanStack Table for server-side queries, stable row selection and page correction after mutations.
- [x] Added product details, validated add and edit forms, archive and restore, and category creation, editing and restricted deletion. Decimal costs stay exact. Missing balances and confirmed zero retain separate meanings.
- [x] Added a same-origin Next.js catalog proxy that verifies the session, checks write origins, keeps responses private and forwards to the workspace-scoped FastAPI endpoints. Documented the [architecture](docs/ARCHITECTURE.md#catalog-access-from-the-web) and [browser-test setup](README.md#test-the-inventory-workspace-end-to-end).
- [x] ESLint, strict TypeScript, production build and Git diff checks passed. The 91 existing Chromium regressions passed. The production checks confirmed route protection and showcase exclusion.
- [x] The isolated catalog suite passed all four cases in Chromium and all four in WebKit with FastAPI, migrated PostgreSQL and controlled ES256 authentication. Verified CRUD, archive and restore, search cancellation, filter and page correction, expired sessions, cross-workspace isolation and 320px navigation.
- [x] Reviewed [desktop and 320px screenshots](docs/DESIGN.md#phase-53-rendered-review) in both themes and [measured production assets](docs/DESIGN.md#phase-53-production-assets). No dependencies added. The TanStack React Compiler warning remains.

### 5.4 Transactional stock movements and inventory history

- [x] Added opening counts, receipts, shipments and signed corrections. Posting writes the immutable ledger and balance in one transaction, coordinates with product archival and uses workspace-scoped keys for safe retries.
- [x] Added product and workspace history endpoints and an Inventory History tab with UTC dates, product search, movement filters, pagination and audit details.
- [x] Verified migration upgrade, downgrade and re-upgrade on disposable PostgreSQL with no model drift. Verified that the downgrade preserves legacy history and refuses to discard posting metadata from new events. All 60 backend tests passed, including concurrency, validation, tenant isolation and rollback.
- [x] ESLint, strict TypeScript, production build and Git diff checks passed. The 91 existing frontend regressions passed in Chromium. The isolated catalog and movement suite passed all seven checks in Chromium and all seven in WebKit. The TanStack compiler diagnostic remains visible.
- [x] Restored the normal local API. The old container served only health and readiness and returned 404 for workspace provisioning. Rebuilt the API against the existing database volume and configured its public Supabase project origin. Verified Alembic head, readiness and the hosted project's public ES256 JWKS. The normal database subsequently showed an authenticated workspace had been provisioned.
- [x] Observed the normal environment persist the browser verification category, product and product edit. Verified the product's stock balance was absent in PostgreSQL.
- [x] Reviewed [stock and history screenshots](docs/DESIGN.md#phase-54-stock-movements-and-history) and recorded [production asset measurements](docs/DESIGN.md#phase-54-production-assets). No dependencies added.
- [ ] Confirm the edited product and Unknown stock state in the normal signed-in browser after reload.

### 5.5 Suppliers and transactional purchase orders

- [x] Added workspace-scoped suppliers, product terms, order drafts, order submission and cancellation, and auditable receipts in `0004_purchasing`. Added protected Suppliers and Purchase Orders pages, with server-backed tables, forms and receipt history.
- [x] Connected receiving to the existing stock ledger. The receipt and order lines, linked movements, balances and resulting order status commit together. Persistent receipt keys prevent duplicate posting. Outstanding cancellation preserves received quantities and their stock movements.
- [x] All 68 backend tests passed with isolated PostgreSQL. Verified fresh upgrade, upgrade from Phase 5.4, downgrade and re-upgrade, preservation of posted stock, and Alembic model consistency. Covered concurrent receipts across orders and concurrent ordinary stock updates.
- [x] Passed nine isolated inventory and purchasing checks each in Chromium and WebKit. Reviewed [supplier and purchase order captures](docs/DESIGN.md#phase-55-suppliers-and-purchase-orders), including the 320px receiving form. Recorded [production asset sizes](docs/DESIGN.md#phase-55-production-assets).
- [x] The 91 existing frontend regressions passed in Chromium. ESLint, strict TypeScript, production build and Git diff checks passed. The existing TanStack compiler diagnostic remains.
- [x] Rebuilt the normal local API on its existing PostgreSQL volume. Confirmed readiness, the new routes, Alembic head and the configured Supabase ES256 signing keys.
- [ ] Verify [the purchasing workflow](README.md#verify-purchasing-in-the-local-workspace) in the normal browser with a real Supabase account.

### 5.6 Live dashboard metrics and analytics integration

- [x] Added the authenticated [dashboard overview contract](docs/INVENTORY_API.md#dashboard-overview) with one SQL statement snapshot, active products, exact unit-specific stock and coverage, classified low stock, outstanding purchase order count, inventory health and five recent movements. Kept the existing schema and authorization boundaries.
- [x] Connected the protected overview through the existing private same-origin proxy. Reused the metric and operation panels, added snapshot refresh and unit disclosures, and linked directly to Inventory History. Preserved genuine missing-data states and deferred demand, risk, recommendations and historical comparisons.
- [x] Passed all 74 backend tests with isolated PostgreSQL, including concurrent receipt and stock updates, tenant isolation and metric boundaries. Reviewed a populated fixture query plan, including its bounded history and existing index use.
- [x] Passed 91 existing Chromium frontend regressions and all 11 integrated inventory, purchasing and dashboard cases in each of Chromium and WebKit. Verified loading, recovery, stale requests, expired sessions, production showcase exclusion and both themes at 320px. ESLint, strict TypeScript, production build and Git diff checks passed. The existing TanStack compiler diagnostic remains.
- [x] Reviewed [desktop and phone screenshots](docs/DESIGN.md#phase-56-rendered-review) and measured [production assets](docs/DESIGN.md#phase-56-production-assets). Dashboard entry grew by 12.05 KiB JavaScript and 0.72 KiB CSS gzipped. No dependencies added.
- [x] Rebuilt the normal local API against its existing PostgreSQL volume. Verified health, readiness, Alembic head and model consistency, the direct and proxied unauthenticated 401 responses, and the configured project's public ES256 JWKS. Compared the single existing workspace's overview snapshot with independent read-only queries of inventory, purchasing and movement records.
- [ ] Confirm the live overview through the normal signed-in browser with the real Supabase account using the [read-only acceptance steps](README.md#verify-the-live-dashboard-in-the-local-workspace).

### 5.7 Security, integration and inventory system audit

- [x] Audited all 35 private API operations. Verified JWT signature and claims, ES256/RS256, missing and expired identity, workspace isolation, validated writes, literal search, same-origin proxy controls and credential exclusion checks. Standardized private cache headers on success, error and protected redirects and contained raw unexpected request exceptions. Documented [security limits and deployment requirements](docs/ARCHITECTURE.md#phase-57-security-and-integration-audit).
- [x] Reproduced and corrected inconsistent purchase order details during concurrent receipts. The header and lines now share a statement snapshot and the exact total is materialized once. Reproduced stale purchasing actions during refresh and corrected refresh and lost-response recovery. Verified composite foreign keys, immutable ledger and receipt idempotency, concurrent posting, archive rules, precision, unknown balances and rollback.
- [x] All 82 backend tests passed with disposable PostgreSQL, including migrations and security regressions. ESLint, strict TypeScript, production build and Git diff checks passed. The Alembic path-separator diagnostic was resolved. The TanStack React Compiler diagnostic remains documented.
- [x] All 91 existing Chromium frontend regressions and all 12 integrated cases per browser passed in Chromium and WebKit. Five affected purchasing and dashboard cases per browser passed again after the final query optimization. Verified production showcase exclusion, themes, 320px layout, keyboard operation, stale reads and expired sessions.
- [x] Reviewed [query plans](docs/ARCHITECTURE.md#query-performance) on isolated scaled data. The 50-line detail cost aggregate executes once, down from 50 executions in the intermediate joined plan. No new indexes, migrations or dependencies. [Production assets](docs/DESIGN.md#phase-57-production-assets) show an overall 0.13 KiB gzipped JavaScript increase, with unchanged CSS.
- [x] Rebuilt the normal API at `0004_purchasing`, verified readiness, OpenAPI routes, Alembic consistency and hosted public JWKS. Read-only row counts and content digests matched across all 11 business tables before and after the rebuild. Local configuration digests matched.
- [x] Documented the [data science handoff](docs/ARCHITECTURE.md#data-science-handoff), including dataset identity and product mapping, sales observations, forecasting provenance and operational integration boundaries.
- [ ] Complete [real Supabase account acceptance](README.md#phase-57-local-acceptance), including the outstanding Phase 5.4–5.6 browser checks.

Phase 5 implementation and isolated verification are closed. Real-account acceptance and deployment-specific security review remain pending.

## 6. Data science pipeline and chronological feature preparation

### 6.1 Dataset acquisition and initial inspection

- [x] Reviewed the existing data science handoff and verified the [official M5 Accuracy source, file listing and applicable data-use rules](docs/DATA_SCIENCE.md#acquisition-and-permitted-use). The intended use is isolated noncommercial research.
- [x] Created and verified the pinned, isolated ML environment in `ml/.venv` with Python 3.14.2, pandas, NumPy and pytest. Production service dependencies are unaffected.
- [x] Implemented read-only CSV discovery, structural validation, chunked quality inspection, calendar and price key coverage, acquisition metadata, SHA-256 fingerprints and deterministic wide-series selection. Documented storage conventions and verified Git exclusions.
- [x] Passed all 14 focused synthetic-fixture tests. Verified bounded chunk access on a separate synthetic wide-data fixture and recorded its [memory measurements](docs/DATA_SCIENCE.md#memory-considerations).
- [x] Confirmed acquisition of the five official M5 CSVs on December 18, 2026. Verified all ZIP member CRCs, byte lengths and SHA-256 fingerprints against the extracted raw files and the [actual inspection report](data/reports/m5-inspection.json).
- [x] Completed [actual data inspection](docs/DATA_SCIENCE.md#actual-inspection--december-18-2026). Verified 30,490 distinct product/store series, 1,913 validation days, 1,941 evaluation days, 6,841,121 weekly price records, complete calendar mapping and identical overlapping sales observations. Documented observed zeros, calendar event blanks and the 1,757,059 absent historical price keys. Zero positive sales observations lacked a corresponding weekly price key.
- [x] Repeated actual-data inspection with smaller chunks and verified identical substantive statistics, fingerprints and the 20-series selection. Actual peak RSS was 400.91 MiB using defaults and 260.12 MiB with smaller chunks. The selected wide rows retained all 1,913 chronological days. All 14 focused tests passed again, and Git exclusions cover the actual raw files and generated report.

**Phase 6.1 is closed.** Official dataset acquisition, initial inspection and acceptance checks are complete. Subsequent data preparation and feature engineering are deferred.

### 6.2 Data cleaning and validation

- [x] Reused the verified Phase 6.1 fingerprints and deterministic subset. Added strict integer, identifier, calendar, event, SNAP and decimal-price normalization. Validated source hierarchy, unique keys and calendar coverage, with missing prices and observed zero sales preserved.
- [x] Implemented bounded wide-to-long processing, a temporary keyed price lookup and read-back join and quantity verification. Stored typed, Zstandard-compressed Parquet development and holdout partitions with an immutable-source provenance manifest. Added only pinned PyArrow to the research environment.
- [x] Preserved exactly 38,260 development records (20 series × 1,913 days, through `d_1913`) and 560 separate holdout records (`d_1914`–`d_1941`). Validated and excluded all 38,260 overlapping evaluation cells. Independent many-to-one joins against the raw subset matched every stored field and quantity.
- [x] Verified deterministic byte-identical Parquet and manifest checksums on repeat execution. A 100-series actual-data run also passed with 191,300 development and 2,800 holdout records. Default preprocessing measured 9.957 s and 159.98 MiB peak RSS; the two data artifacts total 194,894 bytes. [Actual measurements and limitations](docs/DATA_SCIENCE.md#phase-62--cleaning-normalization-and-validation) and the [local manifest](data/processed/m5-prepared/manifest.json) record the results.
- [x] Passed all 35 ML tests and dependency consistency checks. Verified unchanged raw fingerprints, Git exclusions for the generated files and documented reproducible execution. Inventory data and production services are unaffected.

**Phase 6.2 is closed.** Data normalization and validation are complete. Feature engineering, model-fitting splits and model training remain deferred.

### 6.3 Exploratory data analysis

- [x] Implemented a development-only EDA loader and reproducible CLI with explicit validation-history boundaries, typed schema and checksum verification. Reused the 20-series development artifact through `d_1913`; no raw or holdout sales bytes were read for EDA.
- [x] Calculated and documented [actual sales distributions, concentration, seasonality, intermittency, price and calendar associations](docs/DATA_SCIENCE.md#phase-63--exploratory-data-analysis). The 38,260 observations contain 76,789 units sold, 55.11% recorded zero sales and 9.77% missing prices. Marked partial weeks and months and retained all valid sales spikes.
- [x] Generated 14 statistical CSV tables, nine visually reviewed charts and the [local report](data/reports/m5-eda/summary.json). Added the output-free educational [EDA notebook](ml/notebooks/m5-eda.ipynb) and verified all seven code cells through a local Jupyter kernel. Pinned Matplotlib in the research environment and Jupyter dependencies in a separate optional requirements file.
- [x] Passed all 47 ML tests, with 12 additional synthetic EDA tests, dependency consistency and source-integrity checks. Verified all 24 report files reproduced byte-identically. The initial run took 13.06 s and 248.36 MiB peak RSS; a cached repeat took 1.43 s and 246.47 MiB. Generated output totals 1,384,017 bytes. Verified unchanged raw and processed file metadata, development and manifest hashes, and Git exclusions.
- [x] Documented subset limitations, exact reproduction commands, sales versus unconstrained demand, missingness and association limits, and implications for future chronological evaluation and baseline selection.

**Phase 6.3 is closed.** Development-only exploratory analysis and verification are complete. The evaluation holdout remains untouched. Feature engineering, model-fitting splits and model training remain deferred.

### 6.4 Leakage-safe time-series feature engineering

- [x] Implemented a development-only [feature pipeline and typed contracts](docs/DATA_SCIENCE.md#phase-64--leakage-safe-time-series-features), reusing the verified loader and Parquet schema. Built 38 generated features (48 total columns) covering known calendar fields, exact day-based sales lags, shifted rolling windows, expanding intermittent-sales history and strictly historical price observations. Preserved genuine zeros, explicit nulls and warm-up rows.
- [x] Generated the [feature artifact and deterministic manifest](data/processed/m5-features/manifest.json) for all 38,260 original observations, 20 series and 76,789 units sold. Independently verified all 1,453,880 feature cells, original target values, unique series/date keys, chronological alignment and exact missing-value coverage. Passed current-target, future-value and prefix-only leakage checks on every actual series.
- [x] Passed all 65 ML tests (18 new synthetic feature regressions), treating `FutureWarning` as an error. Verified byte-identical Parquet and manifest on repeat runs, Git exclusions, dependency consistency and Git diff checks. Verified all original source metadata and six source hashes, keeping raw evaluation and processed holdout sales bytes unread.
- [x] Measured default output at 1,628,904 bytes of Parquet plus a 24,111-byte manifest. First and repeat CLI executions took 0.590 s and 0.546 s, using 163.33 MiB and 163.81 MiB peak RSS respectively. No dependencies added. Documented the larger-subset benchmark limitation and information availability requirements for future multi-step forecasting.

**Phase 6.4 is closed.** Causal feature generation and verification are complete. The evaluation holdout remains untouched. Chronological model-fitting splits, fitted preprocessing and model training remain deferred.

### 6.5 Temporal splitting and leakage-safe preprocessing

- [x] Implemented [development-only fixed-origin backtesting](docs/DATA_SCIENCE.md#phase-65--temporal-splitting-and-leakage-safe-preprocessing) with three expanding 28-day folds, origins `d_1829`, `d_1857` and `d_1885`. Verified common calendar cutoffs, exact original targets, all 20 series and 1,680 distinct validation labels. Training counts are 36,580, 37,140 and 37,700, each with 560 validation targets.
- [x] Defined the origin-safe model input and separate scoring-label contracts, explicit availability classifications and training-only identity preprocessing. Constructed future calendar inputs directly from dates and static identifiers from training; withheld precomputed future sales/price features and unverified event/SNAP schedules. Preserved label integers, warm-up nulls, price missing indicators and original category strings. Documented MAE, RMSE, WAPE, bias and optional training-scaled MASE definitions.
- [x] Passed all 92 ML tests, including 27 new temporal and leakage regressions, with `FutureWarning` treated as an error. Verified actual folds independently and reproduced identical model inputs for each of the three origins after adversarially recomputing all post-origin development sales, prices and event/SNAP features across all 20 series. Validation labels remain separate and changed in the adversarial checks.
- [x] Reproduced the [fold definitions](data/processed/m5-backtest/folds.json) and [manifest](data/processed/m5-backtest/manifest.json) byte-identically (55,704 bytes total). First and repeat CLI runs took 0.681 s and 0.657 s, using 193.98 MiB and 196.75 MiB peak RSS. Verified 10 original source files' metadata, eight source checksums, Git exclusions and dependency consistency. Raw evaluation and processed holdout sales bytes remain unread. No dependencies added.

**Phase 6.5 is closed.** Temporal validation and origin-safe preprocessing are complete. Model-specific multi-horizon feature construction, model fitting and final evaluation remain deferred.

### 6.6 End-to-end data pipeline integration and final audit

- [x] Added the [development-only integrated pipeline](docs/DATA_SCIENCE.md#phase-66--end-to-end-development-pipeline-and-final-audit), reusing inspection, preprocessing, causal features and fixed-origin backtests. Validated acquisition fingerprints, stage manifests, versions, schemas, model availability contracts and output checksums; published complete bundles atomically. EDA remains optional. No raw evaluation or processed holdout sales bytes were read.
- [x] Preserved the original lightweight 20-series cohort and froze a separate [100-series diagnostic cohort](data/processed/m5-pipeline-diverse/manifest.json) using deterministic identifier-only store/category/department stratification (seed 0). The diverse selection covers all ten stores, three states, three categories, seven departments and 99 distinct products. Both cohorts retain all 1,913 development days. The new lightweight development Parquet, feature Parquet and fold definitions exactly reproduce the original digests.
- [x] Verified all 191,300 diverse development records against selected raw validation sales and independent calendar and price joins, all 4,208,600 lag/rolling cells, all-series prefix/perturbation causality, and 8,400 distinct validation label keys across the three fixed-origin folds. The diverse cohort has 38 generated features, 137,214 recorded zero sales and 44,695 missing prices. All three forecast-origin adversarial checks passed.
- [x] Reproduced all eight artifacts per cohort byte-identically. Lightweight first/repeat executions measured 27.732/27.474 s and 354.39/329.38 MiB peak RSS; diverse first/repeat measured 30.936/31.520 s and 597.23/569.56 MiB peak RSS. Output bundles total 2,003,360 and 7,701,108 bytes respectively. Verified original source metadata, 35 original checksums, both new bundle manifests and Git exclusions for all 53 actual files.
- [x] Passed all 100 ML tests (eight additional integration/adversarial tests), dependency consistency and Git diff checks. Reviewed production route registration, application references, build boundary, tracked data paths and credential exclusions. No additions to production functionality or dependencies.
- [x] Documented [reproduction commands, lineage, fixed cohort and evaluation protocol](docs/DATA_SCIENCE.md#phase-66--end-to-end-development-pipeline-and-final-audit), verified results, resource usage, research-use limitations and future [Datasets workspace contract](docs/ARCHITECTURE.md#phase-6-research-pipeline-and-future-datasets-workspace).

**Phase 6 is closed.** Both research cohorts, their causal feature artifacts, fixed-origin fold definitions and model input contracts are reproducible and verified. The evaluation holdout remains sealed. Model training, hyperparameter selection, genuine model predictions and final holdout evaluation remain deferred to later phases.

## 7. Machine learning, rolling evaluation and model comparison

### 7.1 Baseline demand forecasting models

- [x] Implemented [four transparent fixed-origin baseline forecasts and reusable evaluation](docs/DATA_SCIENCE.md#phase-71--fixed-origin-baseline-forecasting-and-evaluation): naïve, seven-day seasonal naïve, seven-day mean and 28-day mean. Verified frozen Phase 6 cohort manifests. Materialized only bounded historical dated sales for forecasting, then loaded separate scoring labels after all predictions for the origin were complete. Preserved zero observations, explicit missing-data behavior, Float64 predictions and exact Int64 targets.
- [x] Executed all four baselines on both frozen development cohorts and all three 28-day folds. Independently verified 6,720 lightweight and 33,600 diverse predictions, identical scoring keys, and all aggregate/fold/horizon/series metrics. Observed pooled MAEs (naïve, seasonal naïve, 7-day mean, 28-day mean) were 2.2518, 1.9601, 1.7281 and 1.5848 for lightweight; 1.3288, 1.2464, 1.0824 and 1.0446 for diverse. Documented actual RMSE, WAPE and signed bias, horizon behavior and plots with first-fold-history-only example selection. Eight diverse series/model WAPE entries are correctly undefined.
- [x] Published private [lightweight](ml/artifacts/m5-baselines/lightweight/manifest.json) and [diverse](ml/artifacts/m5-baselines/diverse/manifest.json) prediction, metric and chart artifacts with deterministic provenance and separate run telemetry. All nine deterministic files per cohort reproduced byte-identically. Initial/repeat execution took 0.945/0.793 s and 185.77/184.16 MiB peak RSS for lightweight; 1.844/1.794 s and 232.28/233.06 MiB for diverse. Output totals are 667,394 and 641,345 deterministic bytes respectively.
- [x] Passed all 123 ML tests (23 new baseline/evaluation regressions), including adversarial altered-future and truncated-history checks, scoring key alignment, forecast/label access ordering, missingness and zero-denominator handling. Verified unchanged metadata for 53 sources and earlier artifacts, 51 matching content fingerprints, artifact Git exclusions, dependency consistency and Git diff checks. Raw evaluation and prepared holdout sales remain unread. No new dependencies.
- [x] Documented the [measured benchmarks and LightGBM handoff requirements](docs/DATA_SCIENCE.md#phase-71--fixed-origin-baseline-forecasting-and-evaluation) and updated the reproduction and architecture documentation.

**Phase 7.1 is closed.** The four experimental observed-sales baselines and the shared evaluation artifacts are verified for both frozen diagnostic cohorts. Model selection, LightGBM development, final holdout scoring and production integration remain deferred.

### 7.2 LightGBM direct multi-horizon demand forecasting

- [x] Installed pinned LightGBM 4.7.0, SciPy 1.17.1 and Narwhals 2.31.0 in the existing Python 3.14.2 research environment, plus the required macOS OpenMP runtime. Verified deterministic native training and reload. Implemented [origin-anchored supervised examples and one direct global model per cohort/fold](docs/DATA_SCIENCE.md#phase-72--lightgbm-direct-multi-horizon-forecasting), with 29 explicit categorical, historical and target-calendar inputs. Preserved Phase 6 causal feature semantics and training-only category dictionaries, and excluded future realized covariates.
- [x] Froze an eight-day origin stride and 120-round deterministic CPU regression configuration before comparison. Trained 124,320 / 126,560 / 128,240 examples per lightweight fold and 621,600 / 632,800 / 641,200 per diverse fold. Verified complete target windows inside training cutoffs, all 10,080 fixed-origin predictions and native model reloads. No validation-window early stopping, recursive predictions or parameter tuning.
- [x] Evaluated identical frozen label keys using the original pooled evaluation contract. Lightweight LightGBM MAE/RMSE/WAPE/bias were 1.7738 / 3.0843 / 97.10% / +0.3017 (MAE 11.93% higher than MA(28)); diverse results were 1.0219 / 1.9050 / 74.71% / −0.0307 (MAE 2.17% lower). Verified original baseline metrics and documented all fold/horizon/series comparisons, feature importance and forecast plots.
- [x] Published six native text models and [lightweight](ml/artifacts/m5-lightgbm/lightweight/manifest.json) and [diverse](ml/artifacts/m5-lightgbm/diverse/manifest.json) deterministic experiment bundles, with separate timing telemetry. All 14 deterministic artifacts per cohort reproduced byte-identically. Initial training/inference totals were 3.109 s / 2.392 ms for lightweight and 13.017 s / 9.761 ms for diverse. Initial peak RSS was 283.30 MiB / 666.78 MiB. Independently verified 2,274,720 training labels, 40,944,960 origin-feature cells, 10,027,800 original Phase 6 sales-feature cells and all model predictions/metric tables.
- [x] Passed all 130 ML tests (seven new direct-model regressions), dependency consistency and Git diff checks. Verified metadata for 73 original source/artifact files, 71 checksums and Git exclusions. Frozen baseline results remained byte-identical. Original evaluation files remain sealed. Documented the measured [benchmark results and next-phase requirements](docs/DATA_SCIENCE.md#phase-72--lightgbm-direct-multi-horizon-forecasting).

**Phase 7.2 is closed.** The first fixed-origin supervised LightGBM regression model has been trained, evaluated and reproducibly serialized on both frozen development cohorts. The mixed validation outcomes are recorded without final model selection. Recursive forecasting, hyperparameter optimization, final holdout scoring and production integration remain deferred.

## Phase 7.3 — Direct vs recursive multi-step forecasting

- [x] Implemented global one-step LightGBM training and isolated 28-day recursive feedback using the existing origin restrictions, causal Phase 6 sales statistics, training-only categories and frozen historical price snapshot. Preserved fractional values, zero/missing semantics and static identities. Adopted rolling minima/maxima for all three windows and documented the feature-set difference from direct forecasting.
- [x] Trained 4,520 / 4,580 / 4,660 examples in the lightweight folds and 22,600 / 22,900 / 23,300 in the diverse folds. Generated 1,680 and 8,400 valid predictions respectively, with native reload equality and no negative values requiring clipping.
- [x] Compared six methods on identical keys and labels using pooled/fold/series/horizon and seven-day horizon-group metrics. Recursive MAE/RMSE/WAPE/bias were 2.0817 / 3.4551 / 113.96% / +1.1399 for lightweight and 1.1903 / 2.0939 / 87.02% / +0.3831 for diverse. Recursive MAE exceeded direct by 17.36% and 16.48% respectively. Documented horizon deterioration and cohort limitations.
- [x] Published separate ignored [lightweight](ml/artifacts/m5-lightgbm-recursive/lightweight/manifest.json) and [diverse](ml/artifacts/m5-lightgbm-recursive/diverse/manifest.json) native model, comparison, chart and provenance bundles. Both repeated byte-identically. Initial training/inference took 0.221 / 5.010 s and 0.616 / 24.545 s respectively, with 259.45 / 383.83 MiB peak process RSS.
- [x] Passed all 136 ML tests, including six recursive regressions, dependency consistency and Git diff checks. Independently matched 82,560 labels, 1,073,280 lag/mean/min/max cells and all 10,080 scoring targets. Preserved 106 original files by metadata and 103 content fingerprints, with sealed evaluation sources and sample submission checked only by metadata. Verified exclusion of generated artifacts from Git. See [Phase 7.3](docs/DATA_SCIENCE.md#phase-73--direct-vs-recursive-multi-step-forecasting) for the measured results, limitations and reproduction commands.

**Phase 7.3 is closed.** Both strategies and the four original baselines have reproducible development results. Final model selection, tuning, holdout scoring and application integration remain deferred.

## Phase 7.4 — Comprehensive forecast model comparison and backtesting audit

- [x] Verified frozen input and experiment fingerprints, cohort identities, exact fold/date/horizon keys and all 10,080 distinct cohort scoring targets per model against normalized development labels. Recomputed all earlier published metric tables without altering their outputs.
- [x] Published six-model aggregate, fold, 28-step, seven-day horizon group, series, series-fold, store, category, department and origin-history intermittency comparisons. MA(28) led lightweight (MAE 1.5848), and direct LightGBM led diverse (MAE 1.0219). Documented ranking ties, undefined WAPE, sign-preserving bias and group sample counts.
- [x] Evaluated all 15 paired model combinations with item-cluster descriptive intervals. Direct beat MA(28) on 12/20 and 55/100 individual series, while the pooled MAE change was +11.93% and −2.17%. Recorded uncertainty and cohort limitations.
- [x] Ran a separate lightweight matched-origin and shared-feature recursive diagnostic using 13,540 next-day labels, the identical eligible origin set and fixed settings as the frozen direct model. Matched recursive MAE 2.0104 remained above direct 1.7738. Preserved both original strategies and documented distinct training objectives and runtime costs.
- [x] Generated and repeated [lightweight](ml/artifacts/m5-model-comparison/lightweight-matched/report.md) and [diverse](ml/artifacts/m5-model-comparison/diverse/report.md) reports, plots, native matched models and checksum manifests. First runs took 12.628 s / 3.045 s and 332.23 / 341.91 MiB peak RSS. All 36 / 27 deterministic artifacts plus manifests reproduced byte-identically.
- [x] Passed all 142 ML tests, six new comparison regressions, dependency consistency and Git diff checks. Verified 144 original source and earlier artifact metadata records and 141 content checksums; sealed evaluation files and sample submission checked by metadata only. All generated artifacts remain excluded. See [Phase 7.4 results](docs/DATA_SCIENCE.md#phase-74--comprehensive-forecast-comparison-and-backtesting-audit).

**Phase 7.4 is closed.** MA(28), MA(7) and direct LightGBM are the primary benchmark/optimization candidates, with recursive a secondary diagnostic candidate. No final model has been selected and the final evaluation holdout remains sealed.

## Phase 7.5 — LightGBM hyperparameter optimization and experiment tracking

- [x] Implemented bounded deterministic 18-candidate direct LightGBM search with frozen control, validated parameter constraints, unchanged feature and fold protocols, pooled diverse MAE objective, local process isolation, atomic trial publication and compatible-source resumption.
- [x] Completed 18 diverse trials (no failed/skipped trials initially), each with 8,400 predictions on the frozen labels. Control reproduced prior direct predictions exactly. Trial 13 (`trial-03548e5e8132220b`) achieved MAE/RMSE/WAPE/bias of 1.0128 / 1.8827 / 74.04% / −0.0248, a 0.89% MAE reduction versus frozen direct and 3.05% versus MA(28). Configuration and selected trial are recorded in the immutable search manifest.
- [x] Locked trial 13 before the separate 1,680-prediction lightweight diagnostic. Its MAE was 1.7297 (2.48% below frozen direct, 9.14% above MA(28)). Documented fold/horizon/series results, dependence limitations, resource costs and the development selection bias.
- [x] Published [search report](ml/artifacts/m5-hyperparameter-search/direct-v1/summary/report.md), models, forecasts, comparison charts, metrics and checksums. First execution took 287.864 seconds with maximum worker RSS 668.52 MiB (parent peak 260.53 MiB). Resume reused all 18 trials and diagnostic in 2.889 seconds with 213 deterministic fingerprints unchanged.
- [x] Passed all 160 ML tests (18 new cases), dependency consistency, Git exclusion and diff checks. Verified 214 original research source/artifact metadata entries and 211 content fingerprints, with the sealed evaluation sources and sample submission checked only by metadata. See [Phase 7.5](docs/DATA_SCIENCE.md#phase-75--lightgbm-hyperparameter-optimization-and-experiment-tracking).

**Phase 7.5 is closed.** Trial 13 is the selected development-search candidate. Final model selection, final holdout scoring and production deployment remain deferred.

## Phase 7.6 — Final forecasting model selection, reproducible artifacts and ML audit

- [x] Audited frozen development cohorts, all Phase 7 baseline/direct/recursive/model-comparison manifests, all 18 search trials and their diagnostic. Recomputed aligned metrics and locked selection. Published seven-model evidence across folds, horizons, series, stores, categories and intermittency groups.
- [x] Retained MA(28) as provisional simple-model champion and optimized direct trial 13 as the ML challenger. Recorded the mixed cohort evidence, operational costs and selection bias without validation-optimized per-series switching.
- [x] Fit one native final development model through d_1913 using the fixed configuration and all 652,400 eligible supervised samples (latest label d_1912 under original stride). Reload and the offline inference interface reproduced all 2,800 unscored forecasts.
- [x] Published [final model package](ml/artifacts/m5-final/development-v1/manifest.json), selection decision, model card, baseline contract, feature/identity schema, complete evidence, checksum and future sealed-holdout protocol. Manifest SHA-256 `9454342292561f929c13a7e06c239c80e5a9d237a59870c3ce5682156ca21164`. All 23 deterministic files reproduced byte-identically. First run 11.510 seconds and 577.42 MiB peak process RSS.
- [x] Implemented offline validated history input, origin-only native inference, explicit MA(28) fallback and insufficient-data states. Passed all 168 ML tests, eight new regressions, dependency consistency and Git exclusions. Verified 451 original source/artifact metadata records and 448 content fingerprints, with sealed evaluation sources and sample submission checked only by metadata.
- [x] Documented [final decision, artifact contract and Phase 8 integration boundaries](docs/DATA_SCIENCE.md#phase-76--final-forecasting-model-selection-reproducible-artifacts-and-ml-audit).

**Phase 7 is closed.** The final development package remains private research. The evaluation holdout is sealed, final production model selection and deployment are deferred, and Phase 8 has not begun.

## Phase 8.1 — Real sales data foundation and forecast readiness

- [x] Audited the existing workspace inventory/purchasing schema. Verified no customer-sales source existed; documented recorded sales, movements, receipts, purchase orders and unknown-versus-zero coverage boundaries.
- [x] Added revision `0005_daily_sales` with append-only workspace/product/date revisions, exact quantities, UTC business dates, current product unit checks, completeness/provenance and verification metadata, idempotency constraints and safe empty-only downgrade. No backfilled or fabricated sales.
- [x] Implemented private authenticated GET `/api/v1/forecasts/readiness` with a completed UTC origin, 28-day coverage contract, workspace/resource authorization, date-gap and invalid/unverified coverage reason codes, and no workspace provisioning or prediction generation. Existing products have honest insufficient-data responses until verified sales are imported.
- [x] Passed all 90 backend tests on disposable PostgreSQL, including eight new readiness/security/migration cases. Existing Chromium inventory regression 6/6 passed; frontend ESLint (existing TanStack warning), strict TypeScript, production build and all 168 ML tests passed.
- [x] Rebuilt the normal local API after isolated verification. Alembic head `0005_daily_sales`, no new upgrade operations, live health/readiness 200 and unauthenticated readiness 401. All 11 original business table counts and aggregate row fingerprints matched the pre-migration snapshot; the daily-sales table contains zero rows.
- [x] Documented [customer forecasting architecture, API, missing-data semantics, migration and Phase 8.2 handoff](docs/FORECASTING.md). No research model deployment, frontend proxy changes, actual customer test records or holdout access.

**Phase 8.1 is closed.** Verified customer-sales ingestion remains pending Phase 8.2. The isolated M5 research pipeline and sealed holdout remain separate from operational customer data.

## Later phases

8. Forecasting integration
9. Smart recommendations and what-if simulator
10. Advanced features including alerts, datasets and model lab
11. Testing and deployment

## Premium authentication system upgrade

- [x] Redesigned the login, registration, verification, recovery and reset pages using the existing Geist typography, theme tokens, original inventory illustration and accessible UI primitives. Reviewed production desktop and mobile captures in both themes.
- [x] Implemented Supabase Google OAuth through the existing PKCE callback, validated provider redirect destination and handled canceled or failed attempts. Email signup checks mandatory confirmation, enters a verification-pending screen and supports guarded resend with safe rate-limit feedback.
- [x] Verified confirmed identity at login, callback, protected dashboard and same-origin inventory boundaries. Retained local logout, signed recovery authorization, session refresh and the backend's existing subject-scoped workspace authorization.
- [x] The 2026-12-18 read-only hosted settings confirmed email signup and confirmation were enabled and Google was disabled. Documented exact Google Cloud, Supabase redirect, confirmation template, SMTP, rate-limit and live acceptance setup in [docs/AUTHENTICATION.md](docs/AUTHENTICATION.md).
- [x] ESLint (existing TanStack compiler warning only), strict TypeScript, production build and Git diff checks passed. All 96 Chromium frontend regression checks and all 13 isolated Chromium inventory integration checks passed. Current backend source passed all 82 tests against disposable PostgreSQL.
- [x] WebKit passed 16 of 17 local-provider checks, including every authentication-specific test, and both targeted ES256 inventory authorization checks. The mobile navigation test failed its second reverse-Tab focus assertion at the Suppliers link. The 2026-12-19 acceptance audit below resolves this limitation.
- [ ] Confirm the hosted redirect allowlist and email templates, verify SMTP delivery, and complete the authorized real-account [acceptance checklist](docs/AUTHENTICATION.md#live-acceptance-once-configured). The 2026-12-19 acceptance audit verified Google provider enablement.

The application-side upgrade is implemented. The final audit below records the completed WebKit correction and current live acceptance requirements.


### Final authentication acceptance audit — 2026-12-19

- [x] Verified current hosted public Auth settings: Google OAuth enabled, email signup enabled and mandatory email confirmation enabled. Verified public ES256 signing metadata, matching frontend/API project origins, healthy local services, readiness and Alembic head.
- [x] Reproduced the WebKit keyboard failure and verified native macOS Option+Tab link traversal. Fixed the modified-Tab wrap at the dashboard drawer edges. Verified the full forward/reverse focus cycle, Escape, selection and viewport-width focus restoration in Chromium and WebKit.
- [x] Strengthened PKCE confirmation regression to check redirect tampering, private/no-referrer callback headers, used-link rejection after logout and denied inventory access.
- [x] Passed ESLint with the existing TanStack warning, strict TypeScript, production build and Git diff checks. Passed all 96 Chromium frontend checks, 45 WebKit production checks, 17 WebKit authentication/dashboard checks, 13 isolated inventory integration checks per browser and 82 backend regression tests against disposable PostgreSQL.
- [x] Verified identical read-only fingerprints and counts for all 11 existing local business tables and identical Alembic revision before and after the audit. No hosted Auth mutation occurred.
- [ ] Confirm hosted Site URL, redirect allowlist, email templates and custom SMTP in the project dashboard. Complete the authorized [live account checklist](docs/AUTHENTICATION.md#live-acceptance-once-configured), including actual delivery, Google consent and existing hosted account/workspace continuity.

Automated acceptance and the WebKit accessibility fix are complete. Live account acceptance remains pending the project-admin settings and authorized browser/inbox checks. No new dependencies, database migrations, credential changes or ML work were required.

### Cross-browser password recovery — 2026-12-19

- [x] Implemented the dedicated token-hash recovery confirmation route using Supabase verifyOtp with fixed recovery type. Validated the issued identity and signed session, added a 15-minute server-signed HttpOnly recovery grant bound to the provider project, subject and session ID, and retained the legacy PKCE callback and existing Google/signup flows.
- [x] Preserved the reset form and server-side password validation. Verified token replay/expiry denial, rejected ordinary OTP and copied/expired grant access, supported fresh independent browser profiles and kept token hashes out of redirects and application request logs.
- [x] Generated the approved private local recovery signing key while preserving all previous environment values. Verified Git exclusion and zero matches for the key across 53 production client assets.
- [x] Passed ESLint with the existing TanStack warning, strict TypeScript, production build, 99 Chromium frontend checks, 20 WebKit authentication/dashboard checks, 14 isolated inventory integration checks per browser and 82 PostgreSQL backend tests. The ES256 recovery case verified existing workspace and product continuity. No dependency, migration, production data or ML changes.
- [ ] Apply the [exact Supabase Reset password template and Site URL configuration](docs/AUTHENTICATION.md#cross-browser-password-recovery), then verify the actual email and password update in an authorized separate browser/device.

Application-side recovery is implemented and verified with the controlled provider. Actual hosted email and cross-device acceptance remain pending manual template configuration and an authorized inbox.

## Final GitHub security and tracking audit

- [x] Reviewed the existing 29 reachable commits and all 382 intended repository files using checksum-verified Gitleaks 8.30.1, a local exact-credential comparison, binary metadata checks, and 688 unique historical Git blobs. The scanner's single README match in history and the working tree was the documented disposable Docker container command. No real secret exposure was identified. No scanner rules were suppressed.
- [x] Used local OCR on all 87 unique tracked/historical images, checked their textual metadata, and scanned 103 ignored generated text/client files. No credential findings. The user-approved recovery signing secret remained in the ignored, restricted-permission frontend environment and was absent from the production client assets and repository. Supabase's public publishable configuration and synthetic tests were verified separately from private credentials.
- [x] Reviewed and strengthened Git and backend Docker-context exclusions for private environment/credential files, database exports, M5 source files and generated datasets/models, and scratch output. All 46 representative ignore probes passed. All 103 local raw/processed/report/model files were ignored, no matching artifact paths appeared in reachable history, and no previously tracked files matched ignore rules. The source notebook has no stored cell outputs.
- [x] Verified all 66 required file probes, source/test trees, migrations, dependency manifests, npm lockfile root consistency, CI workflow and safe local environment examples. The existing intentionally local-only database development default is rejected by production settings. The official licensed M5 files and generated research artifacts remain local.
- [x] Passed ESLint with the existing TanStack warning, strict TypeScript, production build, 99 Chromium frontend checks, 20 WebKit authentication/dashboard checks, 14 disposable inventory integration cases per engine, 82 backend PostgreSQL tests, all 130 ML tests and ML dependency consistency. Local services reported readiness at Alembic head `0004_purchasing`. Git diff checks passed.

The security and tracking checks support a local commit containing the authentication upgrades and repository exclusion hardening. Live hosted Google consent, SMTP delivery and password-recovery template acceptance remain pending the authorized browser/inbox checks described in docs/AUTHENTICATION.md.

## Phase 8.2 — Verified sales recording, CSV import and historical coverage

- [x] Added authenticated manual recording, paged effective observations, revision history, explicit corrections and bounded CSV import preview/atomic confirmation. Product mapping uses workspace-owned UUIDs and exact base units; no stock movements become sales. User attestation is recorded separately from legacy verification and unverified provenance.
- [x] Added additive revision `0006_sales_ingestion`, immutable accepted import batches and composite provenance links. Verified migration upgrade, legacy sales preservation, empty-ingestion rollback, populated-history downgrade guard, transaction rollback, concurrent replay and conflict handling.
- [x] Added protected Sales History with responsive filtering, manual/correction dialogs, CSV template, row-level validation, explicit commit confirmation, private provenance and live readiness. Sales Analytics and Demand Forecasting remain planned.
- [x] Verified all six readiness cases and correction invalidation with synthetic PostgreSQL fixtures; explicit zero and missing/unknown dates retain distinct meanings. The maximum 500-row fixture (57,683 bytes) measured 40.574 ms preview, 121.233 ms commit, 5.785 ms readiness and 127.90 MiB peak test-process RSS.
- [x] Backend regression suite passed 99 tests; production frontend suite passed 45; local-provider authentication and component Chromium suite passed 54; full authenticated inventory/purchasing/dashboard/sales Chromium suite passed 16; focused WebKit sales suite passed two and navigation suite passed three. Production build, strict TypeScript and ESLint passed (existing TanStack warning).
- [x] Rebuilt the normal local API only; healthy database/API, Alembic `0006_sales_ingestion (head)` with no schema drift, all 12 existing business table row counts and fingerprints matched, new import and sales tables remain empty. Live health/readiness 200 and unauthenticated private routes 401. No user workspace test writes or credential changes.
- [x] Documented the precise [CSV, API, provenance, coverage, idempotency, limits, verification and Phase 8.3 handoff](docs/FORECASTING.md#phase-82--recording-and-import).
- [ ] Live hosted-account sales recording/import acceptance requires authorized genuine sales and user verification; no external source has been independently verified.

**Phase 8.2 implementation and isolated acceptance complete.** Live account acceptance remains pending. Phase 8.3 prediction generation is deferred.

## Phase 8.3 — Secure MA(28) forecast API

- [x] Implemented on-demand 28-day expected sales from 28 consecutive eligible completed UTC dates, including zero sales. Readiness and forecast share one workspace-authorized PostgreSQL statement snapshot of effective revisions. The API preserves fractional daily expectations and exact total units.
- [x] Exposed the read-only ES256-authenticated GET through the existing same-origin session proxy and typed response guard. Insufficient history returns readiness reasons and a null forecast. No dependency, migration, model artifact or forecast persistence was added.
- [x] Verified the full backend suite (104), the production frontend suite (45), local-provider authentication and component tests (54), Chromium inventory integrations (17), and focused WebKit sales/forecast checks (3). The isolated concurrency test committed a real CSV import and then a correction during separate reads. Each response agreed with its own snapshot.
- [x] Measured 20 local synthetic requests at 0.617 ms median SQL execution, 3.760 ms median API latency, 3,779 bytes per measured response and 114.39 MiB peak test-process RSS. See [contracts and reproduction](docs/FORECASTING.md#phase-83--on-demand-customer-ma28).
- [x] Rebuilt only the normal local API, verified health/readiness, secured OpenAPI operation and unauthenticated 401. Database head is 0006_sales_ingestion with no schema drift. Read-only counts showed one product and zero sales before and after.
- [ ] Hosted-account acceptance remains pending. A read-only service check for the sole local product returned insufficient_data, 28 missing dates and a null forecast. A hosted owner session is still required to verify the full HTTP flow.

Phase 8.3 implementation and isolated acceptance complete.

## Phase 8.4 — Controlled LightGBM challenger

- [x] Preserved default MA(28) response and calculation. Added a versioned engine boundary and explicit customer challenger rejection with separate readiness. Verified ES256 protection, tenant denial, private errors and same-origin response checks.
- [x] Verified two independent native loads of frozen Trial 13 against 100 development series × 28 dates each. All saved reference values matched. No retraining, evaluation access or customer inference. Recorded [compatibility, deployment gates and research timings](docs/DATA_SCIENCE.md#phase-84--challenger-compatibility).
- [x] Passed 106 PostgreSQL backend tests, 45 focused ML tests, 45 production and 54 local-provider frontend tests, and three sales/forecast cases in each of Chromium and WebKit. TypeScript and build passed. Lint has the existing TanStack warning. Checked local readiness, bearer denial, Alembic head and [MA(28) request costs](docs/FORECASTING.md#phase-84--controlled-challenger).
- [ ] Hosted owner check pending. Customer LightGBM remains blocked by rights, feature compatibility and independent validation.

Phase 8.4 implementation and isolated acceptance complete.

## Phase 8.5 — Interactive demand forecasting dashboard

- [x] Connected the protected `/dashboard/forecasts` page, sidebar and palette to the existing authenticated MA(28) endpoint and effective sales history. Added active product search, UTC origin validation, exact daily values, two accessible tables, provenance and explicit missing-history guidance.
- [x] Verified 106 backend, 45 production frontend, 54 local-provider, 20 Chromium inventory-stack and six WebKit forecast and sales tests. Production build, strict TypeScript and diff checks passed. ESLint reported only the existing TanStack warning.
- [x] Reviewed both themes and the 320–1440px layouts. Adjusted narrow-table spacing and the mobile header. Documented [measurements, reproduction and Phase 8.6 handoff](docs/FORECASTING.md#dashboard-verification).
- [ ] Hosted owner and manual screen-reader acceptance remain open. No genuine sales were created or edited.

Phase 8.5 implementation and isolated verification complete.

## Phase 8.6 — Final forecasting audit

- [x] Reproduced the separate-read correction race and replaced the dashboard's two requests with one owner-scoped statement snapshot. Preserved default response, MA(28), provenance, no-store handling and research restrictions.
- [x] Verified import replay, readiness transition, corrections, zero and missing history, leap day, switching, accessibility and responsive behavior. Passed 280 automated cases across selected suites, build, TypeScript and diff checks. ESLint retains the TanStack warning.
- [x] Checked unchanged normal database fingerprints, migration head and API readiness. Recorded [measurements, acceptance limits and Phase 9 inputs](docs/FORECASTING.md#phase-86--final-integration-audit).
- [ ] Hosted owner session and manual screen-reader verification remain pending.

Phase 8 implementation and isolated verification closed.

## Phase 9.1 — Stock availability and replenishment readiness

- [x] Added owner-scoped ES256 planning evidence with known versus unknown stock, reconciled open supply, supplier terms, MA(28) eligibility and independent blockers. No policy defaults or recommendations.
- [x] Verified read-only repeatable snapshots across a concurrent receipt, replay, cancellation, missing inputs and tenant boundaries. Local median was 3.976 ms over 20 requests. Alembic remains at 0006_sales_ingestion with no drift.
- [x] Passed 114 backend, 45 production frontend, 54 local-provider and 45 selected ML tests. TypeScript and build passed. ESLint has the existing TanStack warning.
- [x] Recorded [contracts, limitations, reproduction and Phase 9.2 inputs](docs/REPLENISHMENT.md). Hosted owner and manual screen-reader checks remain pending from Phase 8.

Phase 9.1 implementation and isolated verification complete.

## Phase 9.2 — Supplier planning, inbound supply and policies

- [x] Added immutable owner approvals with explicit linked supplier selection, terms snapshot, lead-time basis, review cadence, fixed stock input, order multiple and strict or owner-attested reservation policy. Verified conflicts and invalidation without writing to purchasing.
- [x] Extended snapshot readiness and exposed dated reconciled inbound and GET/PUT policy endpoints through the authenticated typed client. Verified isolation, concurrent updates and private responses.
- [x] Verified migration `0007_replenishment_policy` on disposable PostgreSQL. Local API ready, no drift, 13 existing table fingerprints unchanged and no policy rows.
- [x] Passed 121 backend, 45 production frontend, 54 local-provider, 22 Chromium inventory, four targeted WebKit and 45 selected ML tests. Build and strict TypeScript passed. ESLint retained one existing TanStack warning.
- [x] Recorded [contracts, reproduction, benchmarks and handoff](docs/REPLENISHMENT.md). Original readiness fixture median increased from 3.976 to 4.654 ms with one extra policy lookup.

Phase 9.2 implementation and isolated verification complete. Hosted owner verification remains pending. Phase 9.3 has not started.

## Phase 9.3 — Deterministic periodic-review recommendations

- [x] Added the authenticated read-only recommendation and typed same-origin client, reusing the planning snapshot, verified MA(28) window, fixed owner input, reservation policy and supplier constraints.
- [x] Verified exact arithmetic, 28-day boundary, dated inbound and cumulative timing checks, zero versus blocked states, owner isolation and five interleaved commits.
- [x] Passed 136 backend, 45 production frontend, 54 local-provider, 22 Chromium inventory, four targeted WebKit and 45 selected ML tests. TypeScript and build passed. ESLint retained the existing TanStack warning.
- [x] Confirmed unchanged migration head, no drift and matching operational fingerprints. Recorded [measurements and reproduction](docs/REPLENISHMENT.md#phase-93-verification). One open line measured 4.566 ms median with six statements.

Phase 9.3 implementation and isolated verification complete. Hosted owner acceptance and operational timing assumptions remain unverified. Phase 9.4 has not started.

## Phase 9.4 — Deterministic stock coverage and what-if simulation

- [x] Added read-only exposure and bounded comparison APIs using one approved planning snapshot and all 28 dated MA(28) targets. Preserved exact fractions and flagged conditional coverage following a deficit.
- [x] Added a typed same-origin client and compact Inventory product disclosure with demand change, delayed delivery, hypothetical order, reset and accessible daily comparisons.
- [x] Verified 151 backend, 45 production frontend, 54 local-provider, 22 Chromium inventory, four WebKit integration and 45 selected ML tests. Build and strict TypeScript passed. ESLint retained the existing TanStack warning.
- [x] Checked unchanged head 0007, no drift, local readiness, bearer routes and matching operational fingerprints. Recorded [timings and verification](docs/REPLENISHMENT.md#phase-94-verification) for one and 50 confirmed lines with up to three alternatives.

Phase 9.4 implementation and isolated verification complete. Hosted owner and manual screen-reader acceptance remain pending.

## Phase 9.5 — Replenishment Intelligence

- [x] Integrated the authenticated planning dashboard, authorized deep links, checklist, explicit revision approval, supplier terms, dated supply and exact MOQ and multiple adjustments.
- [x] Added a deferred 28-date coverage chart, accessible tables and up to three local alternatives per read-only snapshot. Tested stale reads, policy conflicts, changed deliveries, zero and negative coverage, mobile layouts and keyboard use.
- [x] Passed 151 backend, 45 selected ML, 45 production frontend and 54 local-provider tests. Passed 26 inventory cases per browser on Chromium and WebKit, then five targeted cases per browser including one new case. Production build and strict TypeScript passed. ESLint retained the existing TanStack warning.
- [x] Verified unchanged head 0007, no schema drift and matching fingerprints across 14 operational tables. Recorded [actual measurements and visual checks](docs/REPLENISHMENT.md#phase-95-verification).

Phase 9.5 implementation and local verification complete. Hosted owner and manual screen-reader checks remain pending.

## Phase 9.6 — Final replenishment integration and security audit

- [x] Verified the sales-to-simulation workflow, owner isolation, revision conflicts, receipt reconciliation and read-only snapshots. No confirmed defect required a code change.
- [x] Passed 151 PostgreSQL, 45 production frontend, 54 authentication/component, 27 Chromium inventory, 27 WebKit inventory and 45 ML contract cases (349 total). Strict TypeScript, build and diff checks passed. ESLint retained the TanStack warning.
- [x] Verified unchanged head 0007 and 14 table fingerprints. Recorded [security checks and timings](docs/REPLENISHMENT.md#phase-96-integration-audit).

Phase 9 closed for local integration. Hosted owner acceptance and manual screen-reader checks remain open. For Phases 10/11, carry forward the evidence snapshot and explicit approval boundaries, and validate delivery and shortage assumptions before operational use. Phase 9 handoff recorded.

## Phase 10.1 — Product onboarding and UX polish

- [x] Added the optional [workspace guide](README.md#set-up-your-first-product) with snapshot-based inventory prompts, accurate public capability descriptions and contextual sales, forecast and planning links. No business logic or data changes.
- [x] Passed 28 Chromium inventory, 45 production frontend and 54 local-provider tests. Of 15 targeted WebKit cases, 14 passed initially and the guide passed on focused rerun after using macOS Option+Tab for link traversal. Verified keyboard access, reduced motion, both themes and 320, 390 and 1440 px layouts.
- [x] Production build, strict TypeScript and diff checks passed. ESLint retained the existing TanStack warning. Gzipped entry changes in KiB were overview 59.73 → 60.39, sales 74.44 → 74.50 and forecasts 57.75 → 57.78. Home stayed at 40.94.

The guide does not track completion. Sales History links to a separate forecast picker. Manual screen-reader and hosted-account acceptance remain pending.

## Phase 10.2 — Portfolio showcase and demo readiness

- [x] Added a static public product tour at `/demo`, linked from landing navigation. Six steps use a fixed synthetic example and a sanitized Phase 9.5 chart. No operational requests or business writes.
- [x] Linked the calculator and tour in both directions. Compared signed day-28 balances side by side and explained why receipt timing and total sales have different effects.
- [x] Passed 46 production Chromium, 55 local-provider and component tests and four targeted WebKit checks. One initial JavaScript-free anchor failure passed three isolated repeats. Added checks for initial position and destination before the successful full Chromium rerun. Lint reported only the existing TanStack warning. Strict TypeScript, production build and diff checks passed. A scoped scan of 62 files found no credential matches. No backend or ML suite rerun.
- [x] Reviewed both themes at 320, 390 and 1440px. Gzipped route entries measured 16.30 KiB for the tour and 40.72 KiB for home (16.21 and 40.69 before final polish). The baseline chart PNG is 42,511 bytes.
- [x] Updated the README and [deployment handoff](docs/ARCHITECTURE.md#phase-11-deployment-handoff). Hosted accounts and manual screen-reader acceptance remain pending.

Local presentation work is complete. Phase 11 has not started.
