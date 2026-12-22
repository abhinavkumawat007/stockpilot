# StockPilot design foundation

Use the [dashboard reference](reference-dashboard.png) for its compact navigation, charcoal surfaces, fine dividers and restrained orange highlights. The existing logo, parcel illustration and favicon retain their own artwork colors. The illustration is decorative. Keep empty states explicit and future destinations non-interactive.

## Token source

[Global CSS](../frontend/app/globals.css) defines the dark default on the root element. The light class replaces theme-dependent values. Tailwind v4 exposes the same values through `@theme inline`. Page styles use `@reference` to consume type and spacing utilities without importing the full stylesheet again.

| Purpose | Variable | Dark | Light |
| --- | --- | --- | --- |
| Canvas | `--bg` | #101010 | #F6F5F3 |
| Card | `--surface` | #191919 | #FFFFFF |
| Elevated | `--elevated` | #222222 | #FAF9F7 |
| Subtle border | `--border` | #2C2C2C | #E4E1DD |
| Strong border | `--border-strong` | #424242 | #CBC6BF |
| Input boundary | `--input-border` | #757575 | #89857E |
| Primary text | `--text` | #F5F5F5 | #18181B |
| Secondary text | `--secondary` | #A3A3A3 | #606068 |
| Muted text | `--muted` | #949494 | #6B6B74 |
| Accent | `--accent` | #FF8552 | #C65024 |
| Links and focus | `--accent-text`, `--focus` | #FF8552 | #AC4018 |
| Amber highlight | `--highlight` | #F4AF60 | #DD963D |
| Success | `--success` | #45C8A0 | #087F60 |
| Warning | `--warning` | #F4AF60 | #895303 |
| Danger | `--danger` | #F16B78 | #C9364D |
| Information | `--info` | #86B7FA | #2B5FA1 |

Use `bg-background`, `bg-card`, `bg-elevated`, `text-foreground`, `text-muted-foreground` and `border-border` for theme-aware surfaces. Reserve the strong border for secondary actions and the higher-contrast input boundary for fields. Use `text-accent-text` for small orange labels. The full accent and amber are decorative highlights.

The fixed `--brand` gradient runs from #EF633D to #F4AF60. Primary actions pair it with #201107 ink. The large display heading uses a separate `--brand-text` gradient with darker light-mode stops. Keep status labels readable without relying on color alone.

## Type and spacing

Geist Sans and Geist Mono are hosted locally. The type utilities include line heights, with weight and tracking where appropriate. Sizes below assume a 16px root.

| Utility | Size | Use |
| --- | --- | --- |
| `text-display` | Fluid up to 70px | Shared display type. The editorial home heading uses a local scale. |
| `text-page` | 26–34px | Page title, capped at 30px on account screens |
| `text-section` | 17–18px | Section titles |
| `text-card-title` | 15px | Summary cards and empty states |
| `text-lead`, `text-body` | 16–18px, 15px | Introduction and body copy |
| `text-description`, `text-nav` | 14px, 13px | Secondary copy and navigation |
| `text-caption`, `text-eyebrow` | 12px, 11px | Captions and short section labels |
| `.metric` | 24–32px | Geist Mono with tabular numbers for quantities and currency |

Use Tailwind’s 4px spacing unit, 16px grid gaps and 22px default panel padding. The [inventory overview](#inventory-overview) aligns its gutters with the topbar at 16–36px. Use 6px inset, 8px control and 12px panel radii. Cards use `--shadow-card`. Reserve `--shadow-raised` for dialogs, the profile menu and account panels. The shared `--dots` texture fades away from text.

## Interaction and verification

- next-themes selects the root class before paint. Dark is the default. Persist explicit choices and follow OS changes in system mode. Test the first rendered canvas against the hydrated color after a reload.
- Use the 2px focus ring for keyboard navigation. The appearance fieldset accepts Tab and arrow keys. The mobile sheet traps focus while open and restores it on dismissal.
- Use 140ms control transitions and 180ms layout transitions. Reduced motion disables transitions, animations and the action arrow movement.
- The sidebar switches to a sheet at 980px. The home hero stacks at 760px. Dashboard metrics use four or two columns based on available content width. Keep long labels legible and test down to 320px.
- The desktop sidebar is 248px expanded and 68px collapsed. A dashboard-scoped preference cookie supplies the initial render state. The width transition uses the shared layout duration and respects reduced motion.
- The collapsed rail keeps accessible names for each entry. Each link shows a tooltip on hover or keyboard focus. The sidebar and command palette list implemented destinations only. Sales Analytics, Model Lab, Alerts and Datasets remain roadmap items. Settings opens the protected account, appearance, password recovery and workspace controls. Use the orange accent and `aria-current="page"` on the active destination.
- On mobile, the drawer has a separate scroll area for navigation, with the brand and close control in view. Escape returns focus to the opener. Selecting Overview moves focus to the main content, and widening past 980px closes the drawer and focuses the desktop toggle. macOS WebKit uses Option+Tab and Option+Shift+Tab for link traversal with its default keyboard preference. The navigation sheet handles the modified Tab wrap at the first and last focusable controls, while Radix provides the ordinary Tab loop and focus containment.
- Check normal text at 4.5:1 or higher and large text, control boundaries and focus indicators at 3:1 or higher. The light canvas needs darker muted text than #71717A. Small orange links use the stronger foreground token.
- Future charts should read `--chart-series`, `--chart-comparison`, `--chart-grid`, `--chart-label`, `--chart-positive` and `--chart-negative` when the resolved theme changes. Include units, dates, accessible summaries and uncertainty when data becomes available.

## Reusable UI components

Run `npm run dev` from `frontend` and visit [the component library](http://localhost:3000/dev/components). Use the appearance switcher for dark, light and system themes. The tabs show preview, loading, empty and error states. Try clearing the view name, switching the chart to a table, opening the sheet or dialog, or selecting a status to change the alert and notification. Sample numbers and graphics live only in this development example.

Keep the showcase import inside the development branch in [page.tsx](../frontend/app/dev/components/page.tsx). A production build prerenders a 404 at this path. The production test checks the HTTP response and scans the static JavaScript and CSS for showcase content.

### Shared controls

The [UI directory](../frontend/components/ui) uses the existing token scale. The root layout loads the control and overlay styles once. All interactive controls retain visible focus and honor the global reduced-motion preference.

| Module | Usage |
| --- | --- |
| `button` | `Button` defaults to a non-submitting primary action. Set `type="submit"` for forms. Variants include secondary, outline, ghost and destructive. Loading disables activation and sets `aria-busy`. Give `IconButton` a descriptive label. Navigation links use `buttonClassName` and retain their destination. |
| `input`, `checkbox` | Supply a visible label. `Input` and native `Select` associate descriptions and validation errors with the control. Input accepts a decorative icon and an end action. `Checkbox` and `Switch` keep native keyboard and form behavior. |
| `card`, `skeleton` | `Card` supplies the panel surface. Arrange `CardHeader`, `CardContent` and `CardFooter` for the context. `Skeleton` is decorative. Place one loading announcement on the containing region. |
| `feedback` | `StatusBadge` and `Alert` support neutral, success, warning, danger and info. Include meaningful text for each status. Danger alerts are assertive. Provide a label for `Progress` and omit its value for indeterminate work. |
| `tabs`, `tooltip` | Label each `TabsList` and pair triggers with panels by value. Use arrow keys to change selection. Wrap a focusable trigger with `Tooltip` for supplementary information. Keep its accessible name independent of the tooltip. |
| `dialog`, `sheet` | Use a trigger with `asChild`, a titled content region and an optional description. Both use Radix Dialog for keyboard containment, Escape and focus return. The sheet defaults to the right. Mobile navigation opens from the left. |
| `toast` | Mount `ToastProvider` around the consuming subtree. Call the function returned by `useToast()` with a title, optional description and tone. Up to three notices are visible. The viewport supports F8, dismissal and pause on focus or hover. Keep essential errors inline. |

### Dashboard composition

Import from [components/dashboard](../frontend/components/dashboard). `PageHeader` and `SectionHeader` provide the heading hierarchy, optional descriptions and actions.

- `MetricCard` accepts a value, optional definition tooltip, comparison, trend direction and tone, and sparkline slot. Zero is valid. Unavailable values display a dash and a reason. Errors display a separate message. Loading renders `MetricCardSkeleton`. See the [overview rules](#kpi-definitions-and-comparisons) for comparisons.
- `ChartCard` accepts header actions, filters and child content without a charting dependency. It displays loading, error, empty or content in that order. Use `EmptyState` to explain missing inputs and `ErrorState` for failures. Supply a retry handler only when an operation can be repeated.
- Keep sample values out of the protected overview. Its metric and forecast panels explain the missing inputs. Connectivity badges reflect the existing service checks.

## Motion and microinteractions

[Motion Lab](http://localhost:3000/dev/components) demonstrates animation in the development showcase. Use **Update sample** to change all four formats and the progress bar. Choose a preset with the arrow keys, replay it, or toggle the skeletons. The motion badge follows the operating system preference. The existing sheet, dialog, toast and feedback examples share this section.

### Choosing an animation

Use the [animation utilities](../frontend/components/animations/) with the Phase 2.1 theme tokens. Leave pages as Server Components. The root `AnimationProvider` sets `MotionConfig reducedMotion="user"`. Tabs load their layout features through `LazyMotion` only where a tab list is mounted. Radix continues to manage selection, focus and dismissal.

| Interaction | Implementation |
| --- | --- |
| Page and card entrances | `motion-rise` moves 5px. `motion-scale` starts at 98.5%. Both start at 80% opacity and settle in 220ms. `motion-stagger` offsets direct children by 24ms, capped at 48ms. Keep these off the navigation shell. |
| Visibility | `motion-fade` and `motion-fade-out` are for transient content. Remove exiting elements after completion. Keep important content visible in the server markup. |
| Controls | Use the 140ms control transition, 180ms layout transition and 80ms press response. Only opt a `Card` into `interactive` styling if it contains a real action. Hover elevation conveys no additional functionality. |
| Selection | The active tab underline uses a damped spring scoped to its list. The appearance indicator moves between the three native radios with a CSS transform. |
| Overlays | Use distinct CSS keyframes for Radix open and closed states. The dialog scales around its center. Sheets follow their opening edge. Exits take 150ms. Toast dismissal waits for the actual exit animation before advancing the queue. |
| Loading | Only active skeletons shimmer. The visible progress fill scales over a stationary native progress control. Forced colors use the native indicator. |

### Numbers and reduced motion

`AnimatedNumber` accepts a finite numeric `value`, an explicit `locale` (default `en-US`), `format` options for `Intl.NumberFormat` and a `duration` in seconds (default 0.55). Pass a fraction for percentage formatting. The first render shows the formatted value. Later changes animate from the current frame. The animation engine loads only on an eligible update. Tabular figures and the final label reserve the target width. Assistive technology receives the final label without intermediate frames.

Use `animateValue` on `MetricCard` to opt numeric values into this behavior. Formatted strings, missing values and loading placeholders stay static. The protected overview has no sample counters.

CSS respects `prefers-reduced-motion` and the React subscription responds to live preference changes. Reduced motion skips counters, movement and shimmer while preserving indicators, focus rings, control states and loading announcements. Keep animation tests tied to completion events, rendered values and focus.

## Chart foundation

Place `LineChart`, `BarChart` or `DonutChart` from `frontend/components/charts/charts.tsx` inside a `ChartCard`. Pass an ordered array of label and value pairs, a numerical column label with units, and a short summary of the trend or comparison. Donut segments use positive values and numbered labels matched to the wrapping legend. Each chart includes a visible summary and a keyboard-accessible data table. Use the card's existing empty, loading and error states while data is unavailable.

The wrapper loads the modular ECharts SVG runtime after mount. It reads the resolved chart, border, surface and text tokens along with the inherited Geist font. Theme and system changes update the same chart instance. ResizeObserver tracks container dimensions, including resizing caused by adjacent panels. Unmount disconnects observers and listeners and disposes the instance. The brief entrance respects the OS motion setting.

Open [Chart Lab](http://localhost:3000/dev/components) in development to see the three sample charts. Toggle **Show sample charts** to exercise the card empty states and chart disposal. The protected dashboard continues to show its existing missing-data states.

### Advanced charts

| Component | Data and interaction |
| --- | --- |
| `ForecastChart` | Pass one row per timestamp in epoch milliseconds, including rows with missing values. The chart uses UTC dates and separates solid history from dashed forecasts. Supply optional lower and upper bounds for dates with predictions. The band stops at missing predictions or bounds, and the date control changes both the plot and table. |
| `HeatmapChart` | Pass row, column and value triples in display order. Cells show numbers as well as color. Gaps display a dash and remain identifiable in the table. Supply a fixed range for comparable views, such as 0–100 for risk percentages. |
| `ScatterChart` | Pass labeled actual and predicted pairs in the same units. Complete pairs appear against the equal-values line. The table includes incomplete rows alongside complete pairs. |
| `HorizontalBarChart` | Pass labeled values for rankings or feature importance. The plot and table sort descending, with missing entries listed last. |
| `Sparkline` | Pass ordered labeled values to the `MetricCard` sparkline slot. The SVG keeps gaps and includes a data table by default. Use `showTable={false}` for short histories to list each observation in the accessible caption instead. |

Use `null` for missing numeric values and preserve valid zero readings. Advanced charts share the token-based tooltip style, number and date formatting, keyboard-accessible tables, and legends for distinct marks. The Chart Lab includes the advanced examples and a demand and stockout risk selector. All Lab data is illustrative.

## Advanced data tables

Use `DataTable` from `frontend/components/data-table/data-table.tsx` with typed TanStack column definitions and stable row IDs. Column accessors supply sortable and searchable values. Cell functions handle presentation, such as text-labeled status badges and tabular figures. Use exact matching for categorical filters. Pass `enableGlobalFilter: false` on columns that should be excluded from the global search.

Client mode sorts, filters and paginates the supplied rows. For future server-backed pages, pass `server.query`, `server.onQueryChange` and a `server.rowCount` for all matching rows. Supply only the fetched page as `data`. Sort, search and filter changes reset the page index. The optional controlled selection stores IDs across pages, and the header checkbox selects the visible page.

The layout uses a native table, sortable header buttons with `aria-sort`, a keyboard-focusable horizontal scroll region, and wrapping toolbar and pagination controls. Keep the primary identifying column visible. Reuse the table skeleton, empty states and retry action for data availability. Open the [Data Table Lab](http://localhost:3000/dev/components) to try these behaviors with sample inventory.

## Interactive controls

Open the [Interactive Controls Lab](http://localhost:3000/dev/components) to try the six controls with sample interactions. They live in `frontend/components/ui/interactive` and share the existing focus, palette and motion tokens.

| Control | Integration |
| --- | --- |
| `CommandPalette` | Supply trusted, implemented destinations and mark planned entries explicitly. The dashboard lists Overview and StockPilot home as destinations. Command or Ctrl + K opens search, arrow keys skip disabled results, Enter navigates, and Escape restores prior focus. |
| `DateRangePicker` | Control `start` and `end` using `YYYY-MM-DD` calendar dates or empty strings. Presets count 7, 14, 30 or 90 inclusive days ending on the current UTC date. Use `validateDateRange` before applying a range. For timestamp queries, use start-of-day UTC through the start of the day after the selected end, with the upper bound exclusive. |
| `FileUpload` | Supply the selected `File` and an update callback. Selection uses the native chooser or drag and drop. Configure accepted extensions or MIME types and a maximum byte count. CSV is the default. A rejected replacement preserves the current file. |
| `DropdownMenu` | Supply actions with stable IDs, accessible labels and optional icons, separators, disabled states or destructive treatment. Keyboard opening moves focus to the first enabled action. |
| `Slider` | Supply the value, range and step. Optional units are announced with the value. The native input supplies keyboard stepping and endpoints. |
| `ConfirmDialog` | Supply a confirmation callback and an optional cancellation callback. Focus starts on Cancel. While the confirmation promise is pending, the dialog blocks dismissal and duplicate activation. Rejections show an inline error. |

## Phase 2 design system audit

The Phase 2 library covers the shared UI primitives above, dashboard headings and states, charts, the data table, and interactive controls. Start with semantic variables in `app/globals.css` and use the showcase to check a component in both palettes before integrating it into a production page. Keep lab fixtures in `app/dev/components`. The labeled [public demonstration](#interactive-product-demonstration) owns a separate example. Data-driven pages should use the explicit loading, empty and error states and supply real data through the existing component interfaces.

The audit checked landing and authentication pages, the protected overview, and the showcase at 320, 375, 390, 768, 1024, 1440 and 1920 CSS pixels. Chart and data tables share a focusable scroll region with explicit Left and Right arrow handling. This covers WebKit's lack of native horizontal arrow scrolling on the focused region. Menus are non-modal, while dialogs and drawers retain modal focus trapping. Both date fields reference the same range validation message.

Chromium axe-core 4.14.1 scans used applicable WCAG 2.0, 2.1 and 2.2 Level A and AA rules on sampled page and overlay states. No automated violations remained in those states after the menu fix. Across canvas, card and elevated surfaces, the sampled normal text tokens reached at least 5.24:1 in dark and 4.84:1 in light. Input borders reached at least 3.45:1 and 3.37:1, and focus indicators 6.61:1 and 5.51:1. Browser checks covered keyboard operation, focus return, accessible chart tables, reduced motion and state announcements. This was a scoped audit. Manual verification with assistive technology remains open.

The initial Chromium layout-shift sample reported a sum of 0 on the landing page, sign-in, dashboard and showcase through font and chart initialization where applicable. The regression tests also cover hydration, animation completion and chart disposal. Keep the ECharts engine lazy and use modular imports when extending it. The data table uses TanStack v8, whose hook mutates the retained instance via `setOptions`. The ESLint React Compiler warning remains visible. Selection, sorting and filtering regressions pass with the current integration.

Firefox was installed, but Playwright could not start a browser session on this macOS 27.2.1 host. Firefox exited with “Could not find profile folder” using both the default temporary directory and `/private/tmp`. The two HTTP-only checks succeeded during that run and do not count as Firefox browser coverage. See the [Playwright macOS Firefox issue](https://github.com/microsoft/playwright/issues/42768).

All 50 Chromium tests and 26 WebKit checks passed. The WebKit run covered the 12 production tests and 14 representative dashboard and showcase tests. ESLint, strict TypeScript and the production build passed with the existing TanStack lint warning recorded above. Total emitted gzipped assets matched Phase 2.6B at 255.22 KiB JavaScript and 13.13 KiB CSS. The landing page references stayed at 178.44 KiB JavaScript and 8.74 KiB CSS.

## Landing page direction

Phase 3.1 follows one product from a shelf to a purchasing decision. The parcel highlighted in the hero reappears as the same orange cell across the three layers of the workflow diagram. Oversized Geist headings carry the story. Small Geist Mono annotations, registration marks, fine rules and a fading grid give the illustrations the feel of a technical drawing. The closing diagonal lines echo the three strokes beside the opening label.

The reference review drew on how [Terminal Industries](https://terminal-industries.com/) explains operational problems and how [United Carriers](https://unitedcarriers.com/) uses short headlines and physical freight imagery. [Riotters’ drone study](https://drone.riotters.com/) informed the technical annotations. [Tubik’s Alphane Labs case study](https://tubikstudio.com/works/alphane-labs) suggested showing a system in layers. The composition, copy and diagram are StockPilot’s own. The original logo and parcel SVG remain unchanged.

### Page structure

[Home](../frontend/app/page.tsx) composes [landing components](../frontend/components/landing/) as server-rendered content. Keep the editorial scale, grid and callouts in [home.css](../frontend/app/home.css). Use the shared theme variables, link button styles and appearance radios.

| Area | Purpose and behavior |
| --- | --- |
| Header and footer | Both use the same section anchors. At 980px and below the header puts links in a native disclosure. Selection, outside interaction or Escape closes the menu. Escape returns focus to the opener. Theme controls remain visible. The footer keeps product and account links visible at every size. |
| Hero | “Know what sells. Before it sells.” pairs with the original inventory drawing. Get started opens registration. How it works jumps to the product workflow. The hero stacks at 760px and below, with the actions before the drawing. |
| The problem | A product selling out at noon illustrates why receipts can understate demand. The buying decision weighs missed sales against cash tied up in stock. |
| How it works | An ordered list describes availability, demand estimation and ordering. `PlanningDiagram` follows the three steps as the visitor scrolls. The text explains every step independently. |
| Interactive demo | **Try demo** jumps to `#demo`. Adjust demand and lead time for the orange parcel, inspect the daily values and check the reorder calculation. |
| Capabilities | The illustrated list describes four available tools and distinguishes workspace records from the sample demo. |
| Account access | Invite visitors to start with their first product. Create account and Sign in open the existing account pages. Try demo returns to the sample scenario. |

### Landing page verification

Full-page captures from the production build in Chromium on December 13, 2026 are stored outside the application bundle.

| Viewport | Dark | Light |
| --- | --- | --- |
| Desktop, 1440 × 900 | [Dark desktop](screenshots/phase-3.1/desktop-dark.png) | [Light desktop](screenshots/phase-3.1/desktop-light.png) |
| Mobile, 390 × 844 | [Dark mobile](screenshots/phase-3.1/mobile-dark.png) | [Light mobile](screenshots/phase-3.1/mobile-light.png) |

After building, run `npx playwright test tests/public.spec.ts --browser chromium` and repeat with `--browser webkit` from `frontend`. All 15 public tests passed in each run. They cover the seven widths from 320px to 1920px, both palettes, system changes, reduced motion, server-rendered content, menu keyboard interaction, in-page navigation and account destinations. All fragment targets were unique and all linked routes returned HTTP 200. No console or page errors appeared in the final capture run.

Chromium axe-core 4.14.1 reported no violations for the sampled WCAG A and AA rules in dark and light desktop, mobile and open mobile menu states. These checks do not establish full WCAG compliance. Manual assistive technology testing remains open.

### Cinematic hero

Phase 3.2 keeps the [headline, actions](../frontend/components/landing/hero.tsx) and [inventory drawing](../frontend/components/inventory-art.tsx) server-rendered. The [scene controller](../frontend/components/landing/hero-scene.tsx) manages visibility, pointer input and a keyboard-accessible pause button. Keep the [hero styles](../frontend/app/home.css) scoped to this scene. The final account section shares the button layout and stays static.

- The eyebrow, headline, introduction and two actions start at 0, 70, 150, 220 and 275 ms. The copy stays readable throughout. Five rows of parcels appear from back to front, spaced 60 ms apart. Transform the outer SVG groups to preserve each parcel’s position, scale and printed details.
- The selected parcel rises above a warm pool of light. The dotted paths, focus brackets and annotation lines resolve in sequence. The scroll arrow moves once. After the entrance, only the selected parcel floats, moving seven SVG units over a five-second cycle. The grain filter stays static.
- Above 980px on fine, hover-capable pointers, the control beside the figure caption pauses and resumes the illustration. Motion’s `inView` suspends animation outside the viewport. Mouse movement shifts the drawing against the fixed grid by up to 6px horizontally and 4px vertically. Pointer updates use a single scheduled animation frame. On exit, pause or unmount the controller detaches the pointer listeners and cancels pending work.
- Touch-capable devices skip parallax. Small screens and coarse pointers get a short entrance with the illustration moving as one piece. Reduced motion and disabled scripting leave the full composition and both links available without animation.

#### Phase 3.2 verification

The production public suite passed all 18 tests in each of Chromium and WebKit. Coverage includes stagger order, pointer movement at the 981px breakpoint, pause and resume, viewport changes, live reduced motion, touch, theme preferences, navigation and JavaScript-free registration access. The right-edge pointer check also passed at 1024, 1080, 1081 and 1440px in Chromium. No layout shifts, console errors or hydration errors appeared during these four Chromium captures.

| Viewport | Dark | Light |
| --- | --- | --- |
| Desktop, 1440 × 900 | [Dark hero](screenshots/phase-3.2/desktop-dark.png) | [Light hero](screenshots/phase-3.2/desktop-light.png) |
| Mobile, 390 × 844 | [Dark hero](screenshots/phase-3.2/mobile-dark.png) | [Light hero](screenshots/phase-3.2/mobile-light.png) |

The measurements sum individually gzipped production chunks in KiB. Home counts unique JavaScript and CSS files referenced in the home HTML. All emitted chunks include deferred assets. Both measures exclude HTML, fonts and screenshots.

| Scope | Phase 3.1 | Phase 3.2 | Change |
| --- | ---: | ---: | ---: |
| Home JavaScript | 179.17 | 180.36 | +1.19 |
| Home CSS | 10.19 | 10.95 | +0.76 |
| All emitted JavaScript | 256.00 | 257.49 | +1.49 |
| All emitted CSS | 14.58 | 15.33 | +0.75 |

### Scroll-driven product story

The [story wrapper](../frontend/components/landing/scroll-story.tsx) surrounds the problem, workflow, demo, capabilities and account sections. Their HTML, links and SVG render on the server. With motion enabled, an intersection observer loads the [story animations](../frontend/components/landing/story-animations.tsx) when the story reaches the top 80% of the viewport. Observing the whole story supports direct anchors and Back navigation to lower sections. Keep these imports out of shared layouts and the hero.

GSAP 3.15.1 supplies ScrollTrigger. The official `useGSAP` hook from `@gsap/react` 2.1.2 scopes the work to the wrapper. [GSAP matchMedia](https://gsap.com/docs/v3/GSAP/gsap.matchMedia%28%29/) groups each responsive configuration for cleanup. Reverting the context releases the story triggers, media queries and inline styles. The workflow cleanup removes its stage marker. Leave other components’ animation contexts alone.

One reversible timeline pairs each numbered explanation with its [SVG plane](../frontend/components/landing/planning-diagram.tsx). The planes paint from bottom to top. Read them in reverse when pairing them with the ordered list. A shared emphasis value drives the rule, title, plane tint and annotation through the existing theme tokens. The stock records plane leads, the demand range draws the first connection, and the order plan completes the path. The labels describe planned functionality. No inventory data or predictions drive this figure.

The problem copy, section numbers, capability drawings and conveyor stripes use shorter scroll ranges. Keep their initial positions close to the resting layout and all copy readable. The hero keeps its separate Motion visibility observer, parallax and pause button.

#### Layout and motion controls

- At 1024px wide and 680px tall or larger, the figure uses native sticky positioning within the workflow. The outer planes move apart by 12 SVG units each. Text remains in normal flow.
- Tablets and shorter desktop windows keep the linked highlights and connectors without sticky positioning or layer separation. At 760px and below, the list precedes the figure and progress follows the figure through the viewport.
- **Story motion** beside **How it works** toggles the scroll effects for the current visit. The button exposes its pressed state and retains keyboard focus. Turning it off restores the complete static diagram. The OS reduced-motion preference disables both the hero and story animations. With scripting disabled, the page keeps all three explanations, diagram labels and native links.
- Native scrolling remains in charge of history and anchors. Back to `/` restored the previous scroll position and stage in both tested engines. In Chromium, Back to `/#how-it-works` returned to the section start even after scrolling farther. No script overrides that fragment behavior.

#### Phase 3.3 verification

After a production build, run `npx playwright test tests/public.spec.ts --browser chromium` and repeat with `--browser webkit` from `frontend`. All 24 tests passed in each engine. The suite checks progression in both directions, keyboard controls, reduced motion, script-free content, responsive positioning, route teardown and remounting, and existing hero and account links. In a separate Chromium check the three story media listeners stayed constant across four resizes, dropped to zero on disable or navigation away and returned on remount. Switching system palettes preserved the active second stage. The full-page captures reported no initial layout shifts or console errors. Firefox and manual screen reader coverage remain open.

| Production captures | Dark | Light |
| --- | --- | --- |
| Desktop full page, 1440 × 900 viewport | [Desktop](screenshots/phase-3.3/desktop-dark.png) | [Desktop](screenshots/phase-3.3/desktop-light.png) |
| Mobile full page, 390 × 844 viewport | [Mobile](screenshots/phase-3.3/mobile-dark.png) | [Mobile](screenshots/phase-3.3/mobile-light.png) |
| 01 Check availability | [Stock records](screenshots/phase-3.3/stage-1-dark.png) | [Stock records](screenshots/phase-3.3/stage-1-light.png) |
| 02 Estimate demand | [Demand range](screenshots/phase-3.3/stage-2-dark.png) | [Demand range](screenshots/phase-3.3/stage-2-light.png) |
| 03 Plan the next order | [Order plan](screenshots/phase-3.3/stage-3-dark.png) | [Order plan](screenshots/phase-3.3/stage-3-light.png) |

The same per-file gzip method as Phase 3.2 gives the following sizes in KiB. The separate story chunk loads after hydration on motion-enabled visits to home. Fresh visits to login, registration and reduced-motion home did not request it. The all-chunks row already includes it.

| Scope | Phase 3.2 | Phase 3.3 | Change |
| --- | ---: | ---: | ---: |
| JavaScript linked from home HTML | 180.36 | 181.91 | +1.55 |
| CSS linked from home HTML | 10.95 | 11.50 | +0.55 |
| Deferred story JavaScript | 0 | 44.52 | +44.52 |
| Home JavaScript including story | 180.36 | 226.43 | +46.07 |
| All emitted JavaScript | 257.49 | 303.59 | +46.10 |
| All emitted CSS | 15.33 | 15.88 | +0.55 |

### Interactive product demonstration

Open [Try demo](http://localhost:3000/#demo). [ProductDemo](../frontend/components/landing/product-demo.tsx) sits after the scroll-driven workflow and before the roadmap. The chart reuses the hero’s selected orange parcel. Its solid history line, dashed scenario with diamonds and hatched lead-time window distinguish the three encodings in both themes. The plot and controls share a surface above a row of `MetricCard` results. Below 901px the controls move under the chart.

#### Sample data and calculation

[calculateScenario](../frontend/components/landing/demo-scenario.ts) uses 14 historical sample days from January 1–14, 2026 UTC and 14 future baseline days from January 15–28. The chart labels the data as illustrative. These daily quantities are fixed examples. The shading marks days included in the sum. It carries no statistical uncertainty information.

1. Multiply each future baseline day by `1 + change / 100`. The demand control accepts integer percentages from −30 through +50. History stays fixed.
2. Sum the first 2–14 future days, starting January 15. Calculate in hundredths of a unit so fractional expectations survive summation.
3. Use 120 units on hand, 48 units of safety stock and zero incoming orders. Compute `max(0, lead-time demand + 48 − 120)`. Select the information button for the calculation and select it again for the explanation.

| Change | Days | Lead-time demand | Illustrative reorder |
| ---: | ---: | ---: | ---: |
| 0% (Reset) | 7 | 100 | 28 |
| −30% | 2 | 18.2 | 0 |
| +25% | 10 | 175 | 103 |
| +50% | 14 | 319.5 | 247.5 |

This is a simplified planning illustration. There is no inventory optimization, pack-size rounding, model inference or ordering action. Keep the fixture local to the landing page. Future authenticated work must use verified Supabase identity, workspace authorization and independently sourced inventory, inbound orders, supplier terms and dated forecasts through the versioned API. Keep provenance and uncertainty visible and retain missing-data states when inputs are unavailable. Never fall back to this sample in the dashboard.

#### Rendering and interaction

- [DemandPreview](../frontend/components/landing/demand-preview.tsx) shares [forecast series](../frontend/components/charts/forecast-lines.ts) with `ForecastChart`. A fixed 0–35 unit axis covers the highest possible sample day of 33 units. Only the drawing connects the last historical point to the scenario. Each date counts once.
- The server renders the default worked example, SVG lines, summary and 28-row table with disabled scenario controls. Hydration enables the native sliders and calculation button. An intersection observer with a 400px margin, focus or pointer activation loads the modular line renderer. The SVG stays until the chart is available. The existing `EChart` wrapper merges options on the same instance, skips resize when dimensions are unchanged, redraws on theme changes and disposes on navigation.
- Hover or focus **Inspect daily demand**. Arrow keys move by day, Home and End jump to the bounds, and Escape hides the tooltip. The range announces the date, period and value. **View data table** uses the same space as the plot to preserve scroll positions. The explanation announces the calculated result independently of the animated frames. Reduced motion updates the numbers immediately.

#### Phase 3.4 verification

From `frontend`, run `npm run build`, then `npx playwright test --browser chromium` and `npx playwright test --browser webkit` separately. All 32 tests passed in each run, including 24 public regressions, four calculation tests and four demo tests. Six additional Chromium regressions covered the shared chart and slider paths in the isolated development showcase. ESLint reported only the existing `useReactTable` warning. Strict TypeScript passed.

The checks covered the original hero and scroll story, slider endpoints, reset, chart and table synchronization, light, dark and system themes, reduced motion, widths down to 320px, script-free content and chart disposal on navigation. In separate touch checks the calculation opened and closed in both engines and the counters made no writes to detached nodes. The eight Chromium captures recorded no initial layout shifts. The section height stayed fixed between the captured scenarios. Scoped axe-core A and AA scans found no violations in these states after darkening the light-theme duration label. Manual screen reader verification remains open.

| Production demo | Dark | Light |
| --- | --- | --- |
| Desktop, 1440px | [Default](screenshots/phase-3.4/desktop-dark.png) | [Default](screenshots/phase-3.4/desktop-light.png) |
| Desktop, +25% and 10 days | [Changed](screenshots/phase-3.4/desktop-dark-changed.png) | [Changed](screenshots/phase-3.4/desktop-light-changed.png) |
| Mobile, 390px | [Default](screenshots/phase-3.4/mobile-dark.png) | [Default](screenshots/phase-3.4/mobile-light.png) |
| Mobile, +25% and 10 days | [Changed](screenshots/phase-3.4/mobile-dark-changed.png) | [Changed](screenshots/phase-3.4/mobile-light-changed.png) |

Sizes below sum individually gzipped production files in KiB. Initial rows count script and style URLs in the home HTML, including the legacy polyfill. Deferred rows use the additional JavaScript files requested in Chromium at each step.

| Scope | Phase 3.3 | Phase 3.4 |
| --- | ---: | ---: |
| Home HTML linked JavaScript | 181.91 | 188.32 |
| Home HTML linked CSS | 11.50 | 15.17 |
| Deferred story, motion enabled | 44.52 | 44.52 |
| Demo approach or activation | — | 195.99 |
| First animated metric change | — | 28.02 |
| All emitted JavaScript | 303.59 | 530.89 |
| All emitted CSS | 15.88 | 19.33 |

The 195.99 KiB comprises 175.67 KiB for ECharts and 20.32 KiB for the help tooltip. Neither loaded on the initial top-of-page visit or fresh sign-in and registration visits. Reduced motion skipped the story and counter downloads. A direct visit to `/#demo` places the demonstration within the activation margin immediately. The chart runtime remains the largest on-demand cost.

### Capabilities and account access

[The capabilities section](../frontend/components/landing/product-story.tsx) follows the sample demo and explains how the private workspace differs. A definition list pairs each name with an explanation. The [SVG illustrations](../frontend/components/landing/capability-art.tsx) show a stock rack, a demand trace, a reorder point and alternative delivery paths. They use schematic shapes without measured values or model output. The text carries the meaning independently, so the SVGs are decorative and hidden from assistive technology.

The [landing styles](../frontend/app/home.css) give the two isometric drawings more space on opposite corners of a shared grid. Above 1100px, each wide panel isolates its illustration behind the copy. At 1100px and below the grid uses equal columns. At 760px and below the drawings follow the copy in one column. Preserve this reading order and keep the diagrams free of controls.

The closing question, “What would you order next?”, brings the orange hero parcel back on a conveyor. **Available now** describes the sample demo, private overview and connection checks. Create account opens `/register`, Sign in opens `/login` and Try demo uses `#demo` to retain the current scenario. The [footer](../frontend/components/landing/navigation.tsx) repeats the product anchors and account destinations. Back to top targets `#top`.

[Story motion](../frontend/components/landing/story-animations.tsx) reveals each drawing as it enters view and brings in the conveyor markings. Turning it off or enabling reduced motion restores the complete diagrams. Content and navigation render on the server and work without scripts. The hero, workflow timeline and demo calculations are unchanged.

#### Phase 3.5 verification

From `frontend`, ESLint completed with only the existing TanStack warning, strict TypeScript passed and the production build succeeded. Running `npx playwright test --browser chromium` and `npx playwright test --browser webkit` passed 36 checks per engine. These included the existing hero, workflow and simulator regressions, lower-page links, keyboard focus, script-free navigation, motion controls and layouts from 320px to 1920px. This macOS WebKit installation uses Option+Tab for link traversal. A new check guards against the drawings covering text at 1440px, 1101px and 320px.

Chromium system theme checks updated the illustrations, headline and footer in both directions. Scoped axe-core A and AA checks of the roadmap, CTA and footer reported no violations across the four desktop and mobile theme combinations. Manual assistive technology verification remains open.

| Full-page production captures | Dark | Light |
| --- | --- | --- |
| Desktop, 1440 × 900 viewport, reduced motion to show all workflow labels | [Desktop](screenshots/phase-3.5/desktop-dark.png) | [Desktop](screenshots/phase-3.5/desktop-light.png) |
| Mobile, 390 × 844 viewport, motion enabled after scrolling to the footer | [Mobile](screenshots/phase-3.5/mobile-dark.png) | [Mobile](screenshots/phase-3.5/mobile-light.png) |

The same per-file gzip comparison uses KiB. The drawings are inline SVG in the server HTML. The complete home HTML measured 19.37 KiB gzipped separately. After the demo loaded, scrolling through the roadmap and footer requested no additional JavaScript in Chromium.

| Scope | Phase 3.4 | Phase 3.5 |
| --- | ---: | ---: |
| Home HTML linked JavaScript | 188.32 | 188.32 |
| Home HTML linked CSS | 15.17 | 15.83 |
| Deferred story, motion enabled | 44.52 | 44.52 |
| Deferred chart and tooltip | 195.99 | 195.99 |
| First animated metric change | 28.02 | 28.02 |

### Final landing page audit

Phase 3 is complete as of December 14, 2026. The final pass retains the cinematic hero, three-stage GSAP workflow, sample forecast and simulator, illustrated roadmap, closing CTA and footer. The skip link now focuses the main landmark. The formula toggle has a visible **Calculation** label. It remains a pressed button and updates the existing explanation. The forecast inspector and data table keep their keyboard controls.

#### Production measurements

Built Phase 3.5 at `5f100b1` and Phase 3.6 with the same Next.js 16.5.1, Node.js 26.15.0 and dependency lockfile. Served each build with `npm run start -- --hostname 127.0.0.1 --port 3114`. Lighthouse 13.8.0 ran three serial cold navigations per profile in fresh headless Chrome 159 processes on arm64 macOS 27.2.1. Desktop used 1350 × 940 with simulated 40 ms RTT, 10,240 Kbps and 1× CPU. Mobile used 412 × 823 with simulated 150 ms RTT, 1,638 Kbps and 4× CPU slowdown.

The table shows medians. These are local lab results. Hosted latency, caching, device performance and field Core Web Vitals require deployment measurements.

| Lighthouse measurement | Desktop 3.5 | Desktop 3.6 | Mobile 3.5 | Mobile 3.6 |
| --- | ---: | ---: | ---: | ---: |
| Performance score | 100 | 100 | 100 | 100 |
| Accessibility score | 100 | 100 | 100 | 100 |
| Best Practices score | 100 | 100 | 100 | 100 |
| SEO score | 100 | 100 | 100 | 100 |
| First Contentful Paint (ms) | 285 | 285 | 1,054 | 1,054 |
| Largest Contentful Paint (ms) | 285 | 285 | 1,054 | 1,054 |
| Cumulative Layout Shift | 0 | 0 | 0 | 0 |
| Total Blocking Time (ms) | 0 | 0 | 15.5 | 3.5 |
| Speed Index (ms) | 496 | 285 | 1,663 | 1,054 |
| Navigation requests | 24 | 15 | 22 | 15 |
| Transferred KiB | 396.68 | 329.22 | 395.04 | 329.22 |

The final cold navigation requested the HTML, two local font preloads, three CSS files, eight scripts and the favicon. Phase 3.5 also downloaded GSAP after hydration and prefetched landing or account data and assets. Landing links now fetch account routes when selected. Scroll approach requests GSAP. Approaching the demo requests three chart chunks, and the first animated number change requests the Motion counter chunk. Direct jumps into the story can request GSAP alongside ECharts. Fresh login and registration loads stayed free of ECharts.

Lighthouse reported the hero introduction as the LCP element. It renders in server HTML alongside the inline SVG hero. The two Geist font preloads total 137.66 KiB of font files. Both fonts appear above the fold and the audit recorded zero layout shift. Lighthouse still identifies stylesheet blocking and the request dependency tree. CSS remains linked to preserve the themed first paint and shared styles. The inline artwork caused no additional image requests. The decorative roadmap and conveyor reuse SVG paths and the selected parcel. The hero grain is static.

| Home assets, individually gzipped KiB | Phase 3.5 | Phase 3.6 |
| --- | ---: | ---: |
| HTML | 19.37 | 19.61 |
| HTML-linked JavaScript, including legacy polyfill | 188.32 | 188.89 |
| HTML-linked CSS | 15.83 | 15.84 |
| GSAP, after story approach | 44.52 | 44.52 |
| ECharts line renderer | 175.67 | 169.58 |
| Calculation help tooltip | 20.32 | 0 |
| First animated metric change | 28.02 | 28.02 |

The Turbopack analysis traced one browser copy of ECharts core and one ZRender SVG renderer to the line chart. The line entry registers line, simple grid and SVG rendering. The demo's keyboard and pointer inspector supplies its own chart tooltip, so the full grid's axis-pointer registration stays in the full chart entry via its tooltip component. Bar, custom, heatmap, pie and scatter installers also stay in that entry. The responsive observer skips unchanged dimensions. Lead time changes the highlight, table labels and totals while reusing the same options callback and plotted data. Demand adjustments update the data on the existing chart instance. Shared chart tests exercised the full registry.

#### Interaction and accessibility checks

Three cold Chromium runs at 390 × 844 used actual DevTools throttling at 4× CPU, 150 ms latency, 200,000 bytes/s download and 84,000 bytes/s upload. After the story loaded, the median jump-to-plot time was 1,293 ms on the baseline and 1,291 ms after the changes. Jumping straight from the hero in the final build took a median of 1,339 ms with both runtimes loading. Median input-to-second-animation-frame time over 24 lead-time adjustments ranged from 26 to 27 ms. An 80-frame scripted workflow scroll peaked at 19 ms per frame in the baseline and final runs. These timings describe the scripted interactions and the local machine.

Both engines suspended the hero float offscreen, detached the two hero pointer listeners on pause, viewport exit and navigation, and restored them when appropriate. GSAP's route cleanup removed the active stage marker. The simulator disposed its chart on navigation. The 4× and throttled runs recorded no unexpected layout shifts. The browser tests also checked dark, light and live system themes, direct section links, workflow progress and reverse scrolling, and widths from 320px to 1920px.

Full-page axe-core 4.14.1 checks reported zero violations in sampled desktop and 320px dark and light states, including the open mobile menu, chart data table and calculation disclosure. Keyboard checks covered the skip link, menus, focus rings, motion controls, sliders, chart inspector, calculation and table controls. Sampled text contrasts were at least 5.72:1 for the hero introduction and 5.70:1 for the primary CTA at its gradient endpoints. The lower of the sampled slider track contrasts was 3.45:1, and its focus ring reached 5.70:1. Visible interactive targets in those sampled layouts reached 24 × 24 CSS pixels. Manual screen reader verification is still open.

From `frontend`, `npm run lint`, `npm run typecheck` and `npm run build` passed. The existing TanStack React Compiler warning remains. `npm run test:e2e` passed 37 Chromium production tests and 38 local-provider and component tests. `npx playwright test --browser webkit` passed 37 production tests. Firefox exited with “Could not find profile folder” before opening the page. The suites verified the dashboard redirect and signed-in missing-data states, auth flows through the local provider, and the development showcase's production 404 and asset exclusion.

#### Metadata and final captures

Home provides a descriptive title, description, Open Graph title, description, type and site name, and the StockPilot SVG favicon. The hero H1, section H2s, landmarks and public links render in the document response. Account routes use `noindex, follow` and the protected dashboard uses `noindex, nofollow` alongside session checks. A canonical URL, absolute Open Graph URL and image, sitemap and social previews need the production origin. Verify them during deployment along with hosted Lighthouse and field measurements.

All four full-page captures use the reduced-motion setting to show the complete illustrations and workflow labels.

| Viewport | Dark | Light |
| --- | --- | --- |
| Desktop, 1440 × 900 | [Desktop](screenshots/phase-3.6/desktop-dark.png) | [Desktop](screenshots/phase-3.6/desktop-light.png) |
| Mobile, 390 × 844 | [Mobile](screenshots/phase-3.6/mobile-dark.png) | [Mobile](screenshots/phase-3.6/mobile-light.png) |

## Inventory overview

Phase 4.1 adapts the [original reference](reference-dashboard.png) to the protected [dashboard](../frontend/app/dashboard/page.tsx). The existing sidebar, topbar, account menu and command palette frame a compact row of four metrics. A wide demand plot anchors the page with inventory health and stockout risk alongside it. The lower row gives activity more room than replenishment. The final strip keeps service health separate from business data. A successful service check says nothing about the availability of inventory records.

### Layout and component use

[Overview](../frontend/components/dashboard/overview.tsx) renders on the server for authenticated visits. It uses the existing `PageHeader`, `StatusBadge`, `MetricCard`, `ChartCard`, `EmptyState` and button styles. The session check uses a small `Skeleton` with a status announcement. Once it completes, missing values stay static. Use the shared rise and stagger classes for the content entrance. The navigation stays in place, and reduced motion skips the entrance and shimmer.

[Overview styles](../frontend/components/dashboard/overview.css) respond to the width inside the dashboard gutters. This lets the grid adapt when the sidebar changes width without a window resize. The overview uses Geist for headings, tabular Geist Mono for values, muted dividers and orange icons over a faint dot texture.

| Available width at 16px root | Composition |
| --- | --- |
| 53rem and up (848px) | Four metrics. The demand panel spans two rows beside a column at least 19rem wide. The lower pair uses a 1 to 1.35 width ratio. |
| 39rem to below 53rem | Two metrics per row. Demand spans both columns. Health and risk sit side by side, followed by two equally sized operations panels. |
| Below 39rem (624px) | Controls move under the heading. Metrics keep two columns. All other panels stack in reading order. Below 21rem, KPI numerals use a smaller size and definition controls retain a 24px target. |

### Data boundaries

The protected page passes no business values to the overview. Its workspace message explains that setup and imports are planned. Both reserved controls are disabled native buttons with lock icons. Products, stock on hand, low stock and open orders each identify the missing source. A dash has a screen-reader label of “No data”. A measured zero remains a valid number.

The [parcel drawing](../frontend/components/dashboard/demand-illustration.tsx) occupies the empty chart area without implying sales or a projection. The health bar stays hatched until counts exist. Its definition list pairs every category with a count or explicit missing state. Risk, replenishment and activity explain their respective inputs. No chart engine, dashboard fixture or date picker is needed on this route.

When authorized data becomes available, populate each slot independently. Verify the Supabase subject, workspace membership and resource access before reading private records through the versioned API. Inventory counts and thresholds determine stock classifications. Sales need product identifiers, units and dates. Forecasts require validation, and risk and replenishment also depend on availability, supplier terms and inbound orders. Activity requires recorded movements. Preserve missing inputs and distinguish failures from empty results. Keep the landing demonstration and all lab fixtures out of these data paths.

### Dashboard Lab

Run `npm run dev` in `frontend`. Choose **Open Dashboard Lab** in the component showcase or visit [the populated preview](http://localhost:3000/dev/components?lab=dashboard). The [development branch](../frontend/app/dev/components/page.tsx) imports the [lab](../frontend/app/dev/components/dashboard-lab.tsx) only for this query. It uses the same overview with an explicit sample workspace and illustrative data label. It has its own return link and theme switcher, with no account or service requests.

**Sales dates** opens the shared `DateRangePicker` in a keyboard-accessible dialog. The inclusive UTC range filters the November 2026 sample sales, summary and table. The December forecast horizon and inventory snapshot stay fixed. The [Demand intelligence panel](#demand-intelligence) uses `ForecastChart` for both sales-only and forecast views so changes keep the same plot instance. The existing `HorizontalBarChart` keeps all five risk category names legible at 320px.

### KPI definitions and comparisons

All four values are workspace-scoped snapshots. The cards use the same definitions in the protected overview and lab. Focus, hover or activate the information button to read a metric’s definition.

| KPI | Calculation and unit | Required inputs |
| --- | --- | --- |
| Products | Count distinct active products at the snapshot date, in products. | Product catalog with stable IDs and effective active status. |
| Stock on hand | Sum physical quantities at workspace locations in base units. Include reserved units that remain on site. Exclude incoming orders until received. | Dated inventory balances or movements and unit conversions. |
| Low stock | Count active products where total on-hand stock is greater than zero and less than or equal to the applicable reorder threshold, in products. **Out-of-stock products are excluded.** Count each product once. | Active catalog, dated on-hand balances and workspace-level thresholds per product. Missing thresholds or balances must be resolved before reporting a complete total. |
| Open orders | Count distinct issued purchase orders with units still due, including partially received orders, in orders. Exclude drafts and canceled or fully received orders. | Purchase orders, line quantities, status and recorded receipts at the snapshot date. |

[The metric contract](../frontend/lib/dashboard-metrics.ts) describes ready, loading, unavailable and failed responses. Readings carry an ISO UTC calendar date and a non-negative safe integer or `null`. An omitted metric or missing reading displays the required source. Future consumers should validate incoming data and provide current and previous snapshots with the same workspace and filter scope. History should be chronological and unique by date, with explicit null readings for gaps.

Compare the current snapshot with the preceding period's closing snapshot using `(current − previous) / previous × 100`. An earlier snapshot with a positive denominator supports a percentage. Equal counts yield 0%. A drop to zero yields −100% from a positive baseline. A zero baseline shows the dated prior count and omits the percentage. Missing history shows “No prior reading”. Direction describes the movement. The warning tone highlights an increase in low-stock products. Other movements use neutral styling, including decreases in low stock, since a decrease can also follow stockouts.

The cards use tabular numerals and abbreviate values from 100,000 upward. The definition and accessible value retain the exact count. The lab’s **October KPI snapshot** switch changes the month-end KPIs, inventory health totals and sample risk snapshot date. Its fixed July–November KPI series includes a missing August balance and zero October orders. The SVG sparklines preserve gaps and expose the dated readings in their captions. The existing number animation runs on value updates and settles immediately under reduced motion. Demand, replenishment and activity keep their own sample periods.

### Phase 4.1 verification

On December 14, 2026, `npm run lint` exited successfully with the existing TanStack `useReactTable` warning. Strict TypeScript and the production build passed. `npm run test:e2e` passed 37 Chromium production tests and 40 isolated account and component tests. The targeted WebKit run passed two production checks and nine local-provider and component checks. The existing offline Docker test image passed 30 pytest checks.

Both engines checked anonymous redirects, logout, the four missing metrics and five panels, disabled controls, keyboard skip and focus return, Cmd/Ctrl + K, planned destinations, sidebar persistence, drawer navigation and the lab date and table controls. Authenticated checks used the loopback identity provider. The overview fit 320, 375, 390, 768, 1024, 1440 and 1920px in both palettes. Live system changes and reduced motion were also exercised. Chromium axe-core scans found no violations in ten sampled states across the overview and lab, at 1440px and 390px in both themes and at 320px in dark mode. Manual screen reader verification remains open.

Production returned HTTP 404 for `/dev/components` and `/dev/components?lab=dashboard`. Searches of production browser and server assets found no Dashboard Lab fixture or style markers. The following estimates sum individually gzipped files from the Phase 3.6 build at `318e7db` and Phase 4.1. Dashboard totals deduplicate the route's client entry files, root scripts and legacy polyfill. They exclude HTML, the server component payload and fonts.

| Production scope, KiB | Phase 3.6 | Phase 4.1 |
| --- | ---: | ---: |
| Dashboard entry JavaScript | 213.01 | 213.01 |
| Dashboard entry CSS | 11.99 | 13.19 |
| All emitted browser JavaScript | 529.38 | 529.38 |
| All emitted CSS | 20.01 | 21.21 |

These full-page Chromium captures use reduced motion. The signed-in captures use the local test provider with external requests blocked, so service checks show **Unavailable**. The separate service refresh regression covers successful and failed checks.

| View and viewport | Dark | Light |
| --- | --- | --- |
| Protected overview, 1440 × 900 | [Desktop](screenshots/phase-4.1/desktop-dark.png) | [Desktop](screenshots/phase-4.1/desktop-light.png) |
| Protected overview, 390 × 844 | [Mobile](screenshots/phase-4.1/mobile-dark.png) | [Mobile](screenshots/phase-4.1/mobile-light.png) |
| Dashboard Lab, 1440 × 900 | [Desktop](screenshots/phase-4.1/lab-desktop-dark.png) | [Desktop](screenshots/phase-4.1/lab-desktop-light.png) |
| Dashboard Lab, 390 × 844 | [Mobile](screenshots/phase-4.1/lab-mobile-dark.png) | [Mobile](screenshots/phase-4.1/lab-mobile-light.png) |

### Phase 4.2 verification

ESLint, strict TypeScript and the production build passed on December 14, 2026. ESLint still reports the TanStack compiler warning. The full Chromium suite passed 40 production and metric checks plus 42 local-provider and component checks. WebKit passed 18 targeted checks, including three pure metric cases. During the initial Chromium run the account assertion matched duplicate email text during a transition. Scoping the assertion to the topbar resolved the failure on rerun.

Checked the two-column layout at 320px, dark and light themes and live system preferences. Browser checks exercised keyboard and touch definitions, reduced motion, genuine zero, zero-denominator comparisons and separate unavailable, loading and error states. Chromium axe-core reported zero violations in ten sampled dashboard and lab states. Manual screen-reader verification remains open.

Production returned HTTP 404 for the development showcase and Dashboard Lab. The asset scan found no lab fixtures. Compared with Phase 4.1 at `db4609e`, dashboard entry assets changed from 213.01 to 214.57 KiB of JavaScript and 13.19 to 13.36 KiB of CSS. All emitted browser assets went from 529.38 to 530.11 KiB of JavaScript and 21.21 to 21.38 KiB of CSS. These are sums of individually gzipped assets using the Phase 4.1 method. The KPI sparklines render as SVG and the protected overview has no chart engine.

The updated captures use the local account provider, reduced motion and the same 1440 × 900 desktop and 390 × 844 mobile viewports as Phase 4.1. External service requests were blocked during capture.

| View | Dark | Light |
| --- | --- | --- |
| Protected overview, desktop | [Desktop](screenshots/phase-4.2/desktop-dark.png) | [Desktop](screenshots/phase-4.2/desktop-light.png) |
| Protected overview, mobile | [Mobile](screenshots/phase-4.2/mobile-dark.png) | [Mobile](screenshots/phase-4.2/mobile-light.png) |
| Dashboard Lab, desktop | [Desktop](screenshots/phase-4.2/lab-desktop-dark.png) | [Desktop](screenshots/phase-4.2/lab-desktop-light.png) |
| Dashboard Lab, mobile | [Mobile](screenshots/phase-4.2/lab-mobile-dark.png) | [Mobile](screenshots/phase-4.2/lab-mobile-light.png) |

### Demand intelligence

The protected overview shows the original parcel illustration and explains the required inputs. The Dashboard Lab offers **Sales only**, **Sales and forecast**, **Forecast with bounds**, and loading, unavailable and error previews. The December 1–10 forecast is illustrative. Choose a category, then a product if needed. Changing the category clears the product selection. When the selected sales window is empty, the forecast can still appear independently.

The plot uses a solid line for recorded sales and a dashed line for forecasts. Optional bounds appear as a shaded band. When both periods are shown, the first forecast date has a vertical line and a text label. Keyboard-operable legend buttons toggle the layers. The totals and **View data table** retain all values in the current filters. Pointer tooltips show dates, visible values and bounds. The table distinguishes missing values from dates outside a series' period. At 320px the filters stack and wide tables scroll within the card.

#### Data contract and calculations

Product and category IDs identify the selected scope. Historical records carry UTC calendar dates and unit sales. A forecast run carries its generation date, inclusive horizon, target and optional model ID and evaluation metadata. Evaluation metadata identifies its own reporting window and metric, with MAE in units or WAPE in percent. Typed panel states cover ready, loading, unavailable and error. [Demand analytics contract](../frontend/lib/demand-analytics.ts)

- Historical sales count fulfilled units and can be limited by available stock. An estimate of unconstrained demand is a separate quantity. A model's future forecast must declare whether its target is unit sales or unconstrained demand.
- Supply at most one reading per product, series and UTC date. Invalid dates and observations outside their source period are ignored. A duplicate invalidates that product's reading for the day. An explicit zero is an observation. A missing, invalid or null reading leaves a gap.
- Product and category filters intersect. A daily total requires a valid reading for every selected product. Period totals sum the complete days and show their coverage. The November aggregate covers 29 of 30 days because one sample reading is missing.
- A forecast starts on or after its generation date and after the historical source period. Selecting a different historical range leaves its horizon intact. The view omits dates between the displayed periods. Bounds must bracket the forecast and leave visible gaps where missing. The application displays per-product bounds for a single product. A combined interval would require a separately validated forecast for that scope.

Future FastAPI integration should verify the Supabase identity and authorize the workspace and selected resources. Validate units, dates, bounds and model metadata at the API boundary. Supply bounded reporting windows and one compatible forecast run for the selection. Use the existing versioned API. The protected overview currently renders the unavailable state without a chart engine.

#### Phase 4.3 verification

ESLint, strict TypeScript and the production build passed on December 14, 2026. ESLint reported the existing TanStack warning. All 18 targeted tests passed in each of Chromium and WebKit, including three pure analytics tests per run. The authenticated tests used a loopback provider. Tests checked missing and zero data, date boundaries, filtering, legend and tooltip behavior, cutoff rendering, chart resizing and disposal, themes, reduced motion and production exclusion.

The production dashboard entry remained at 214.57 KiB JavaScript and 13.36 KiB CSS, individually gzipped. Total emitted browser assets changed from 530.11 to 530.15 KiB of JavaScript and 21.38 to 21.44 KiB of CSS. The production showcase returned HTTP 404 with and without the Dashboard Lab query. The asset scan found no demand lab fixtures or lab-only styles.

Chromium axe-core reported zero violations in ten sampled states. The screenshots use reduced motion. The protected captures use the loopback account provider with external service requests blocked. The populated captures show the illustrative bounds for the Socket set.

| View | Dark | Light |
| --- | --- | --- |
| Protected overview, desktop | [Desktop](screenshots/phase-4.3/desktop-dark.png) | [Desktop](screenshots/phase-4.3/desktop-light.png) |
| Protected overview, mobile | [Mobile](screenshots/phase-4.3/mobile-dark.png) | [Mobile](screenshots/phase-4.3/mobile-light.png) |
| Dashboard Lab, desktop | [Desktop](screenshots/phase-4.3/lab-desktop-dark.png) | [Desktop](screenshots/phase-4.3/lab-desktop-light.png) |
| Dashboard Lab, mobile | [Mobile](screenshots/phase-4.3/lab-mobile-dark.png) | [Mobile](screenshots/phase-4.3/lab-mobile-light.png) |

### Inventory health and stockout risk

Inventory Health shows the total number of active products and each stock band's count and share. Healthy means stock above the reorder threshold. Low stock means positive stock at or below that threshold. Zero stock is out of stock even when the threshold is missing. Missing or invalid balances and positive balances without a usable threshold go in **Unknown**. Duplicate stock readings contribute one unknown product. Shares use the entire product count, including unknown stock, and are rounded independently. A known empty catalog shows zero products with no percentage denominator. An unavailable catalog shows dashes.

Stockout Risk uses the existing horizontal bar chart to rank categories by the count of products with a supplied high-risk assessment. The chart labels the assessment date and forward horizon. Its data table shows how many products were assessed in each category. A category with no assessments has a missing count. An assessed category can have zero high-risk products. Current low stock is a stock classification. Future stockout risk depends on the assessment and its evidence.

The [contracts and aggregation helpers](../frontend/lib/inventory-health.ts) identify workspace products and categories and accept a batch of assessments with a shared date and horizon. Assessed records carry a risk level and references to supporting inputs. Unassessed records can carry a reason. Missing and duplicate assessments are excluded from the assessed count. Future integration should validate the batch, scope and product IDs behind workspace authorization and supply the evidence and model output through the versioned API.

The Dashboard Lab's **Health and risk sample** selector previews complete, partial, empty and unavailable states. The partial fixture includes a missing stock balance, a missing threshold and a category without any assessments. These illustrations use fixed outcomes. The protected dashboard continues to show unavailable stock and unassessed risk.

Lint, strict TypeScript and the production build passed. ESLint reported the existing TanStack warning. Eight focused checks passed per browser across the final Chromium and WebKit runs. The checks covered 320px, live system palette changes, reduced motion, keyboard definitions, partial and empty fixtures, dashboard protection and showcase exclusion. The tooltip test waits for hydration and scrolls the trigger into view before activation. Both showcase URLs returned HTTP 404, and the production asset scan found no fixture markers. Dashboard JavaScript held at 214.57 KiB gzipped and CSS grew from 13.36 to 13.41 KiB. Total emitted JavaScript held at 530.15 KiB and CSS grew from 21.44 to 21.49 KiB.

### Replenishment insights and inventory activity

Replenishment cards show the product, SKU, category, suggested quantity, priority and UTC assessment time. **Reason and evidence** is a native disclosure with the supplied method and version, current stock, lead time, expected lead-time demand, safety stock, incoming units and evidence. Missing inputs remain unavailable and quantities of zero remain visible. A completed assessment without recommendations has its own empty state, alongside loading, unavailable and error states.

An inventory movement records a transaction that has already occurred. Receipts add stock, shipments remove stock, and adjustments may have either sign. The activity list shows the product and SKU, text-labeled movement type, signed quantity, UTC transaction time and optional reference. A replenishment recommendation is a planning output with an assessment timestamp and forecast inputs. It does not change the movement history or stock balances.

The [operations contracts](../frontend/lib/inventory-operations.ts) describe the two payloads separately. A future authorized FastAPI response should validate stable IDs, quantities in consistent base units, UTC-offset timestamps, movement signs and the scope and source of each recommendation. Return recent movement records newest first. Display only references and evidence the current workspace may access.

The development-only Dashboard Lab uses fixed illustrative assessments and movements. **Replenishment preview** switches between five states. **Sample movement type** filters receipts, shipments or adjustments independently. The protected dashboard continues to show the original unavailable messages.

Lint, strict TypeScript and the production build passed. ESLint reported the existing TanStack warning. Four focused tests passed per browser in Chromium and WebKit, checking keyboard disclosure, all recommendation states, filtering, 320px layouts, system themes, reduced motion and authenticated unavailable states. Fixed UTC formatting resolved a server and WebKit punctuation difference during hydration. Both showcase URLs returned HTTP 404 and the production asset scan found no operations fixtures. Dashboard JavaScript remained at 214.57 KiB gzipped and CSS grew from 13.41 to 13.68 KiB.

### Phase 4 closeout and Phase 5 handoff

Phase 4 delivers the protected dashboard shell, the six independently populated panel areas and their development previews. The production page still renders the unavailable business states. Its health and readiness probes are independent. Successful probes confirm the API and its database connection while business data may still be unavailable. If readiness fails, the database badge reads **Not verified** because an HTTP or transport failure cannot confirm the database's condition. The checks send no account token and never change business data.

#### Frontend contract boundaries

| Area | Inputs and rules for the integration |
| --- | --- |
| KPI cards | Use one workspace-scoped snapshot date for comparable cards. Compare periods with the same filters and base units. An omitted metric or a null value is unavailable. Use zero when the source confirms zero. [Metric contract](../frontend/lib/dashboard-metrics.ts) |
| Demand Intelligence | Supply at most one recorded-sales observation per product and UTC day. Return the historical reporting period and the forecast horizon independently. Specify the forecast target, generation date, and bounds and evaluation metadata when available. Unknown observations remain gaps. Recorded sales describe completed sales even when stock constraints limit those sales. [Demand contract](../frontend/lib/demand-analytics.ts) |
| Inventory Health | Supply one reading per active product, with stock rolled up across the selected locations and a threshold in the same base unit. Missing stock is unknown. Zero stock is out of stock. Positive stock at or below its threshold is low stock. A positive balance with a missing threshold has unknown classification. [Inventory contract](../frontend/lib/inventory-health.ts) |
| Stockout Risk | Supply assessed or unassessed records scoped to a shared date and forward horizon. Show coverage independently of high-risk counts. Current low stock supplies one input to an assessment and does not establish future risk. [Risk contract](../frontend/lib/inventory-health.ts) |
| Replenishment Insights | Supply an assessed quantity, method and evidence with the underlying forecast, safety stock, on-hand and incoming quantities. A ready response with no recommendations is an empty assessment. Unavailable inputs and read failures retain their own states. [Operations contract](../frontend/lib/inventory-operations.ts) |
| Recent Inventory Activity | Supply posted movements with immutable IDs, product ID and SKU, occurrence time, movement type and signed change in base units. Sort newest first with a stable tie-breaker. A receipt, shipment or adjustment changes stock. A recommendation has no effect on the movement ledger. [Movement contract](../frontend/lib/inventory-operations.ts) |

Use stable product and category IDs across payloads. Names and SKUs are display fields. Use ISO UTC calendar dates for snapshots and inclusive reporting boundaries, and ISO 8601 timestamps with an explicit offset for events and recommendation assessments. Normalize inventory inputs to one base unit per product and validate quantity limits. KPI counts and recorded daily sales use non-negative safe integers. Forecast expectations may be fractional. If future products require fractional physical stock, the API and KPI contract need an agreed precision before accepting it. At the UI boundary, use a ready state only after a successful scoped read. Empty collections represent a known absence, while partial results carry coverage and unavailable values. Map request progress and failures to loading and error states.

Introduce any private `/api/v1` read or write only after FastAPI verifies the Supabase JWT and authorizes workspace membership and resource access. Validate the DTOs with Pydantic. Derive quantities from scoped records and return explicit timestamps and coverage. The dashboard should receive a consistent snapshot after a posted movement and should never use Lab fixtures as fallback data.

| Dashboard values | Earliest real inputs |
| --- | --- |
| Products | Phase 5 can populate the count once authorized product records and active status exist. |
| Stock on hand | Phase 5 can populate it after opening balances or complete movements establish physical stock. Incomplete balances stay unavailable. |
| Low stock and Inventory Health | Phase 5 can populate health counts and coverage once the catalog and balances exist. The low-stock KPI requires usable thresholds for classifiable positive balances across its scope. |
| Recent Inventory Activity | Phase 5 can display recorded receipts, shipments and adjustments once movement history is posted and queryable. |
| Open orders | Requires purchase order lines, states and receipts. Inventory balances alone cannot supply it. |
| Demand Intelligence, Stockout Risk and Replenishment | Sales history can appear when dated sales records are integrated. Forecasts, forward risk and recommendations still require validated model outputs and the relevant stock, supplier and order inputs. |

#### Final verification

ESLint, strict TypeScript and the production build passed. The existing TanStack React Compiler warning remains. One full Chromium run passed 45 public and calculation checks plus 46 local-provider and component checks. WebKit passed two production checks and 16 representative dashboard checks. Together the checks covered unavailable, loading, empty, partial and error states, service failure and recovery, widths down to 320px, themes, reduced motion, keyboard navigation, hydration and chart disposal. The production showcase returned HTTP 404 with and without the Dashboard Lab query, and the production asset scan confirmed fixture exclusion.

Chromium axe-core found zero violations across six sampled states. These were the protected desktop dark and 320px light dashboard, the mobile navigation drawer, the command palette, and the Lab in partial-data and error states. Manual screen-reader testing remains open. Firefox was not rerun because Playwright previously failed during profile initialization on this host. See the [Phase 2 audit](#phase-2-design-system-audit).

Compared with Phase 4.5 at `ef4677f`, dashboard entry JavaScript grew from 214.57 to 214.60 KiB gzipped. Dashboard CSS held at 13.68 KiB. Total emitted JavaScript grew from 530.15 to 530.18 KiB and CSS held at 21.77 KiB, using the same per-file gzip method. Git diff checks passed.

## Phase 5.3 inventory workspace

Inventory is available from the dashboard sidebar, mobile drawer and command palette. The breadcrumb links back to Overview. Both views keep filters and the add action above the data table. On narrow screens, the toolbar and pagination wrap and the table scrolls within its labeled region. Use Left and Right while the region has focus. The add and edit dialogs use a two-column field layout on desktop and a single column on mobile. Shared components supply the focus indicators, reduced-motion behavior and dark, light and system themes.

Products default to all catalog statuses. Filters narrow the view by category or active status. Search matches SKU and product name, and the Product and SKU column headers sort on the server. The total comes from FastAPI. When an archive, restore or category deletion leaves a page past the end of the results, the table requests the last available page. Selection uses product IDs and persists across query updates while the Products view stays open. The first-use state points to category creation before the first product can be added.

The balance and catalog status are separate columns. Unknown balances remain unknown and a confirmed zero is out of stock. Low stock requires a positive balance at or below a known threshold. Catalog creation records the product and leaves its balance unknown. Archive and restore preserve product history. The edit form displays exact-decimal costs and locks the base unit when a stock balance exists. FastAPI also guards the base unit when movement history exists. Categories can be deleted only when no product references them.

The shared TanStack wrapper keeps the existing React Compiler compatibility diagnostic. The table uses controlled query and selection state and stable product and category column definitions. Sort, filter, pagination and selection were exercised against the live test catalog. See the [catalog access architecture](ARCHITECTURE.md#catalog-access-from-the-web) and [isolated browser-test setup](../README.md#test-the-inventory-workspace-end-to-end).

### Phase 5.3 rendered review

Desktop captures use a 1440px viewport. The 320px captures show the catalog and the scrollable add form. All populated examples came from the isolated PostgreSQL test workspace.

| View | Dark | Light |
| --- | --- | --- |
| First-use inventory | [Empty workspace](screenshots/phase-5.3/empty-dark.png) | |
| Populated inventory | [Recorded zero](screenshots/phase-5.3/products-dark.png) | [Unknown balance](screenshots/phase-5.3/products-light.png) |
| Categories | [Categories](screenshots/phase-5.3/categories-dark.png) | [Categories](screenshots/phase-5.3/categories-light.png) |
| Product dialogs | [Add product](screenshots/phase-5.3/add-product-dark.png) | [Edit product](screenshots/phase-5.3/edit-product-light.png) |
| Mobile | [320px inventory](screenshots/phase-5.3/mobile-dark.png) | [320px inventory](screenshots/phase-5.3/mobile-light.png) and [add dialog](screenshots/phase-5.3/mobile-add-light.png) |

The 91 existing Chromium regressions and all four isolated catalog tests in each of Chromium and WebKit passed. The catalog checks exercised exact-decimal entry, field errors, keyboard menu and dialog focus, stale responses, connection failures, expired sessions, cross-workspace access and theme switching. The test stack ran FastAPI with migrated PostgreSQL and a controlled ES256 Auth fixture. Hosted Supabase catalog acceptance remains open.

### Phase 5.3 production assets

Sizes are summed per-file gzip sizes from the production route manifests and emitted static chunks, using the Phase 4.6 measurement method. Phases 5.1 and 5.2 left the frontend unchanged.

| Scope | Prior JS | Phase 5.3 JS | Prior CSS | Phase 5.3 CSS |
| --- | ---: | ---: | ---: | ---: |
| Dashboard overview entry | 214.60 KiB | 215.58 KiB | 13.68 KiB | 14.47 KiB |
| Inventory entry | — | 266.36 KiB | — | 13.63 KiB |
| All emitted chunks | 530.18 KiB | 680.72 KiB | 21.77 KiB | 24.08 KiB |

The inventory entry references 57.90 KiB of JavaScript and 1.53 KiB of CSS chunks that the overview entry does not reference. Its entry assets contained no chart runtime or Dashboard Lab markers. The production showcase continued to return HTTP 404.

## Phase 5.4 stock movements and history

The product action menu offers Initialize stock for an active product whose balance is unknown. Once stock is recorded, the same menu offers Receive, Ship and Adjust stock. The dialogs display SKU, base unit, current stock and the estimated resulting stock. An opening count and a correction ask for a reason. Field errors and posting conflicts stay inside the dialog. While a request is pending, submission and dismissal are locked. An unconfirmed response offers a retry with the original posting key. Product details links directly to that product's history.

History uses the existing server-controlled table. Search by product name or SKU, filter by movement and UTC dates, and page through the matching records. Movement details show the reference, actor subject, supporting notes, posting balance and separate occurrence and posting timestamps. Numeric signs and movement labels communicate inventory changes independently of badge color. On mobile the toolbar wraps and table scrolling stays inside the labeled region. Stock dialogs use a single column at phone widths and stay above queued notifications.

| Screen | Capture |
| --- | --- |
| Receive stock | [Dark desktop](screenshots/phase-5.4/receive-stock-dark.png), [320px dark](screenshots/phase-5.4/mobile-receipt-dark.png) |
| Ship stock | [Light desktop](screenshots/phase-5.4/ship-stock-light.png) |
| Adjust stock | [Light desktop](screenshots/phase-5.4/adjust-stock-light.png) |
| Product details after posting | [Light desktop](screenshots/phase-5.4/product-details-light.png) |
| Transaction history | [Dark desktop](screenshots/phase-5.4/transaction-history-dark.png), [320px light](screenshots/phase-5.4/mobile-history-light.png) |

These captures use isolated PostgreSQL records with a controlled identity fixture.

Browser verification covered 91 existing Chromium regressions and seven isolated inventory checks in each of Chromium and WebKit. The stock tests exercised posting, retries after a lost response, 320px dialogs, keyboard focus, theme switching and workspace authorization. The backend suite passed 60 tests with isolated PostgreSQL.

### Phase 5.4 production assets

Measurements sum per-file gzip sizes from the production route manifests and emitted chunks, as in Phase 5.3.

| Scope | Phase 5.3 JS | Phase 5.4 JS | Phase 5.3 CSS | Phase 5.4 CSS |
| --- | ---: | ---: | ---: | ---: |
| Inventory entry | 266.36 KiB | 269.82 KiB | 13.63 KiB | 13.85 KiB |
| Dashboard overview entry | 215.58 KiB | 215.79 KiB | 14.47 KiB | 14.47 KiB |
| All emitted chunks | 680.72 KiB | 684.39 KiB | 24.08 KiB | 24.29 KiB |

The inventory entry has no chart runtime or Dashboard Lab fixture markers.

## Phase 5.5 suppliers and purchase orders

Suppliers and Purchase Orders are available in the protected dashboard navigation and command palette. The lists use server-backed search, filters and pagination. Supplier details separate contact information from per-product terms. Lead time and cost stay visibly unknown when absent.

The purchase order form adds product lines one at a time and previews the exact total in the selected currency. Order details show ordered, received, cancelled and outstanding quantities separately. Issued orders display receipt and cancellation actions according to their current state. Confirmations name the action and inform the operator whether it affects stock. The receipt dialog asks only for items that arrived. After a confirmed receipt, the order and receipt history refresh. Opening Inventory fetches its current stock and associated movements. The overview's analytic panels receive no purchasing data in this phase.

The desktop views use the existing dashboard shell and date, money and status typography. At 320px the procurement heading wraps and fields stack. Tables confine sideways scrolling to their labeled regions. Receipt detail dialogs show audit fields and the identifiers of the linked stock movements.

| Screen | Isolated Chromium capture |
| --- | --- |
| Supplier details and product terms | [Dark desktop](screenshots/phase-5.5/supplier-terms-dark.png) |
| Multi-line purchase order draft | [Light desktop](screenshots/phase-5.5/draft-order-light.png) |
| Receive a delivery | [Light desktop](screenshots/phase-5.5/purchase-receive-light.png), [320px dark](screenshots/phase-5.5/purchase-receive-mobile-dark.png) |
| Completed order and receipt history | [Light desktop](screenshots/phase-5.5/purchase-order-history-light.png) |

Verification passed 91 existing Chromium frontend regressions, nine integrated inventory and purchasing checks in each of Chromium and WebKit, and 68 backend tests. The browser runs used controlled Supabase identity with real FastAPI and isolated PostgreSQL. The rebuilt normal API is ready at the new migration revision. [Real-account acceptance](../README.md#verify-purchasing-in-the-local-workspace) remains pending.

### Phase 5.5 production assets

Values are summed per-file gzip sizes from production route manifests and emitted chunks, using the Phase 5.4 method.

| Scope | Phase 5.4 JS | Phase 5.5 JS | Phase 5.4 CSS | Phase 5.5 CSS |
| --- | ---: | ---: | ---: | ---: |
| Dashboard overview entry | 215.79 KiB | 216.14 KiB | 14.47 KiB | 14.73 KiB |
| Inventory entry | 269.82 KiB | 271.69 KiB | 13.85 KiB | 14.11 KiB |
| Suppliers entry | — | 245.99 KiB | — | 14.77 KiB |
| Purchase Orders entry | — | 246.90 KiB | — | 14.77 KiB |
| All emitted chunks | 684.39 KiB | 711.81 KiB | 24.29 KiB | 25.22 KiB |

## Phase 5.6 live dashboard overview

The existing overview composition, four KPI positions, distribution bar, original demand illustration and dashboard shell now consume a workspace-scoped operational snapshot. The header shows its UTC statement timestamp and a refresh action. The existing date range and global filters remain disabled. Metrics are current operational totals, independent of the currently deferred historical demand reporting controls.

| Panel | Live behavior |
| --- | --- |
| Products | Active catalog count, including a genuine zero for an empty workspace. |
| Stock on hand | Known whole quantities grouped by exact base unit, accompanied by recorded-balance coverage. A single unit shows its recorded total. Mixed units show a keyboard-operable Unit totals disclosure with exact sums and coverage per unit. An entirely unknown balance set displays a dash and coverage. |
| Low stock | Observed count of active products with positive known stock at or below a known threshold, accompanied by classification coverage. With no classified products in a nonempty catalog, the value is unavailable. Zero stock is out of stock. |
| Open orders | Distinct issued or partially received purchase orders with outstanding quantities. |
| Inventory health | Healthy, low, out and unknown counts and shares of the entire active catalog. An empty catalog has its own explanatory message. |
| Recent inventory activity | Latest five movements including opening counts, signed stock changes, units, UTC timestamps, recorded references and evidence disclosures. View history links to the existing Inventory History tab. |

Products and open orders reuse `MetricCard` with the existing animated numbers, accessible definitions and compact formatting. Stock aggregates preserve arbitrary-size integer precision and display the full amount to assistive technology. The unit disclosure and movement rows stay within the existing 320px grid. The health visualization remains a lightweight labeled CSS distribution bar. Neither the live KPI cards nor the activity panel require a chart runtime. Loading replaces previous snapshot values with skeletons, request errors show explicit retryable feedback, and expired sessions return to sign-in. Public service connectivity remains independent of operational coverage.

The existing Dashboard Lab retains clearly labeled example comparisons and forecast content, excluded from production. The live overview has no period comparisons or sparklines because the available ledger does not establish historical catalog membership, thresholds and purchasing snapshots for comparison dates. Demand Intelligence, Stockout Risk and Replenishment Insights continue to show unavailable states. See the [response and coverage rules](INVENTORY_API.md#dashboard-overview) and [integration architecture](ARCHITECTURE.md#live-dashboard-overview).

### Phase 5.6 rendered review

The following captures show real committed records in an isolated PostgreSQL database, accessed through the test identity provider. Both themes and reduced-motion mode were checked before capture. The normal development database was kept read-only during metrics verification.

| State | Capture |
| --- | --- |
| New workspace | [Desktop dark](screenshots/phase-5.6/dashboard-empty-dark.png) |
| Partial purchase receipt | [Desktop dark](screenshots/phase-5.6/dashboard-partial-order-dark.png) |
| Populated overview and mixed-unit totals | [Desktop dark](screenshots/phase-5.6/dashboard-populated-dark.png), [Desktop light](screenshots/phase-5.6/dashboard-populated-light.png) |
| Populated at 320px | [Mobile dark](screenshots/phase-5.6/dashboard-mobile-dark.png), [Mobile light](screenshots/phase-5.6/dashboard-mobile-light.png) |

All 74 backend tests passed against isolated PostgreSQL. All 91 existing frontend Chromium regressions and all 11 integrated inventory, purchasing and dashboard tests in each of Chromium and WebKit passed. These verify snapshot consistency, exact coverage, authenticated workspace isolation, committed receipt updates, stale-response cancellation, retry, session changes, keyboard history navigation and the development showcase's 404 and production asset exclusion. ESLint passed with the known TanStack React Compiler diagnostic. Strict TypeScript and the production build passed. The normal API reports readiness at `0004_purchasing` with no model drift. Read-only database checks matched the operational snapshot. Verification in a signed-in hosted Supabase browser remains pending.

### Phase 5.6 production assets

The table uses summed per-file gzip sizes from the production route manifests and emitted static chunks, continuing the Phase 5.5 measurement.

| Scope | Phase 5.5 JS | Phase 5.6 JS | Phase 5.5 CSS | Phase 5.6 CSS |
| --- | ---: | ---: | ---: | ---: |
| Dashboard overview entry | 216.14 KiB | 228.19 KiB | 14.73 KiB | 15.45 KiB |
| Inventory entry | 271.69 KiB | 272.62 KiB | 14.11 KiB | 14.11 KiB |
| Suppliers entry | 245.99 KiB | 246.41 KiB | 14.77 KiB | 14.77 KiB |
| Purchase Orders entry | 246.90 KiB | 247.79 KiB | 14.77 KiB | 14.77 KiB |
| All emitted chunks | 711.81 KiB | 715.82 KiB | 25.22 KiB | 25.93 KiB |

The dashboard entry grows by 12.05 KiB JS and 0.72 KiB CSS as it adds the authenticated snapshot read, shared inventory response validation, state handling and live controls. No dependencies were added.

## Phase 5.7 inventory system audit

The existing catalog, procurement and overview layouts retain their shared navigation, semantic tokens and compact phone composition. Purchasing detail views now keep the action buttons disabled while their previous record is awaiting refresh, and announce the refresh via a status message. Previous data is retained only for the same selected record. An earlier error clears when another record or a new retry starts. A delivery whose response was interrupted triggers an order and receipt-history refresh when the operator closes its dialog. Closing an unconfirmed stock movement similarly refreshes the catalog balance. When retrying the same operation, the original posting fingerprint and idempotency key are preserved.

The regression audit covers real isolated FastAPI and PostgreSQL workflows, including catalog creation and editing, counted opening stock, receipts, shipments, adjustments, supplier terms, draft orders, partial delivery, completion, cancellation, history, overview refresh and session expiration. Tests exercise keyboard-triggered actions and menus, both palette choices, system theme, reduced motion, 320px table containment and mobile dialogs, delayed responses, recoverable errors and hydration. The development showcase remains a production 404 and its illustrative fixtures remain excluded from production assets. The audit reuses the existing rendered layouts and screenshot review from Phase 5.6.

Verification passed all 82 backend tests with isolated PostgreSQL and all 91 existing Chromium frontend regressions. All 12 integrated inventory, purchasing and dashboard tests passed in each of Chromium and WebKit. The final order-query optimization was followed by five focused purchasing and dashboard checks in each browser, all passed. ESLint completed with one known diagnostic, strict TypeScript passed after the test server stopped, and the production build passed. The earlier concurrent typecheck encountered a transient missing generated Next.js test-route types file while the development server rewrote it. No typing check was disabled. Playwright subprocesses also reported a harmless `NO_COLOR`/`FORCE_COLOR` environment warning. Hosted-account acceptance and manual screen-reader and Firefox coverage remain open.

### Phase 5.7 production assets

The same route-manifest and per-file gzip measurement used in Phase 5.6 gives the following totals.

| Scope | Phase 5.6 JS | Phase 5.7 JS | Phase 5.6 CSS | Phase 5.7 CSS |
| --- | ---: | ---: | ---: | ---: |
| Dashboard overview entry | 228.19 KiB | 228.22 KiB | 15.45 KiB | 15.45 KiB |
| Inventory entry | 272.62 KiB | 272.67 KiB | 14.11 KiB | 14.11 KiB |
| Suppliers entry | 246.41 KiB | 246.49 KiB | 14.77 KiB | 14.77 KiB |
| Purchase Orders entry | 247.79 KiB | 247.86 KiB | 14.77 KiB | 14.77 KiB |
| All emitted chunks | 715.82 KiB | 715.95 KiB | 25.93 KiB | 25.93 KiB |

The overview entry increased by 0.03 KiB JS gzipped and overall emitted JS by 0.13 KiB. CSS size is unchanged. No dependencies were added. The existing TanStack React Compiler warning is retained. Inspection of `useReactTable` in the installed v8.21.3 package confirms that it mutates the stable table instance through `setOptions` on each render. The compiler deliberately skips unsafe memoization. Sorting, filters, pagination and selection were verified in the component and inventory scenarios. No compiler settings or lint directives were changed.

## Premium authentication upgrade

The login, registration, verification, recovery and reset screens share the existing Geist typography, semantic surfaces, appearance-switching controls and form primitives. Desktop account screens pair a compact form surface with the original static isometric inventory artwork and an editorial workspace description. Below 900px the form takes priority and the artwork is hidden. Google and email sign-in are clearly separated, with branded Google identification, visible password toggles, responsive controls and reduced-motion support. The verification screen gives inbox instructions, a guarded resend countdown, safe errors and a return-to-login link. The existing design tokens and underlying application layouts are reused. See [authentication setup](AUTHENTICATION.md) for the verified provider status and live acceptance steps.

### Sales History (Phase 8.2)

The protected workspace navigation includes Sales History and Demand Forecasting. Sales Analytics remains planned. The view uses the existing typography, semantic theme surfaces, PageHeader, SectionHeader, DataTable, FileUpload, Dialog, Input, Select, Checkbox, Alert and StatusBadge. Product and inclusive UTC date filters sit alongside a readiness summary on desktop and stack on phones. The current-revision table confines horizontal scrolling to its accessible region. Manual and correction dialogs keep separate coverage/source inputs and explicit attestations, preserve null quantities, and return focus to the invoking control. The CSV dialog uses an empty template, file constraints, bounded row-preview scroll region, explicit confirmation and transaction-confirmed result feedback. Revision disclosures expose history and immutable batch metadata. Genuine empty, error and loading states use existing components. No sample customer sales appear in the protected workspace.

### Phase 8.5 forecast workspace

Demand Forecasting uses the existing sidebar, palette, PageHeader, sales product picker, UTC date field, MetricCard and ChartCard. The control row stacks on phones. Four desktop metrics become two columns, and the provenance panel moves below the prediction table. A coverage progress indicator and actionable reasons replace metrics when history is incomplete. The no-selection state links to inventory without showing sample data.

The deferred SVG chart uses a solid historical line and separate dashed prediction line with distinct symbols, a vertical cutoff and keyboard-operable legend. Both tables use scoped headers and focusable scroll regions. The theme and motion settings follow the existing chart wrapper. Reviewing light and dark captures exposed a partially visible unit column on narrow screens. Compact spacing now fits the fixture at 390px, with a scroll hint for long values and smaller widths. Screenshots are generated outside source control. See [test commands and measurements](FORECASTING.md#dashboard-verification).

### Phase 8.6 consistency audit

The existing layout is unchanged. One authenticated response drives the four summary cards, history and forecast series, cutoff, 56-date accessible alternative and 28 daily predictions. Changing product or origin removes the old report immediately. Refresh retrieves the latest committed revisions. An insufficient window presents coverage and sales-entry guidance without drawing a baseline at zero. See [verification and limitations](FORECASTING.md#phase-86--final-integration-audit).

### Phase 9.4 product coverage disclosure

Inventory → View details opens the existing product dialog. The 28-day stock coverage disclosure loads live evidence only when expanded. Native labeled fields allow one scenario at a time. Reset discards hypothetical inputs and rereads the baseline. The comparison displays the recorded starting quantity and owner-approved buffer separately from projected end-of-day net coverage. Exact daily tables distinguish expected sales, confirmed quantities and what-if receipts. Negative and below-buffer cells carry text. A focusable table region contains horizontal scrolling at phone widths. The compact disclosure uses the existing dialog, theme tokens and controls without an additional chart runtime.

### Phase 9.5 Replenishment Intelligence

The protected planning page puts the active-product picker and evidence checklist before four compact metrics. The coverage chart and order explanation sit side by side on wide screens. Supplier approval evidence and open deliveries precede the unsaved scenario studio and scrollable comparison tables. At narrow widths, panels stack and metrics retain two columns. Table headers and the first column stay visible when scrolling.

The deferred ECharts SVG uses stable case symbols and theme colors, a zero line, dotted buffer and separate confirmed and hypothetical receipt markers. Dashed segments after the first deficit have text equivalents. Only coordinates use floating point. Tooltips, case summaries and keyboard-scrollable daily data preserve exact API values. The chart respects reduced motion. Labeled native controls, a review step, required attestation, dialog focus handling and clear blocked states support keyboard use. See [verification and captures](REPLENISHMENT.md#phase-95-verification).

### Phase 10.1 Workspace guide

The live overview shows a native disclosure after a successful snapshot. The shortcut offers a category and product starting point when there are no active products, then highlights active products without a recorded balance. A known zero counts as recorded. When all active balances are known the shortcut disappears, while the guide remains available. Loading and failure states never imply an empty catalog.

The ordered guide links to all six workflows in the [first-product sequence](../README.md#set-up-your-first-product). The disclosure supports Enter and Space. Links wrap into a single column on phones. No animation, saved progress, extra fetches or inferred completion badges are required. Product-level forecast and replenishment prompts replace claims about missing data that the overview cannot verify. Sales readiness links to the forecast picker. A ready forecast links to current planning for the authorized product, without carrying a historical origin into planning.

### Phase 10.2 Public product tour

**Product tour** opens `/demo` from desktop, mobile or footer navigation. **Try demo** still opens the interactive landing calculator. The tour follows one synthetic SKU, BRG-6204, through six steps. The same step buttons wrap into two rows on phones. Pressed state, an underline, a polite live region and native buttons support keyboard navigation without motion. Appearance uses the existing theme control.

The calculator links to supplier rules in the tour, and the tour footer links back to the calculator. The scenario step compares signed day-28 balances side by side, even at 320px. Labels and units distinguish baseline (−138) from what-if (−161.6) without relying on color. The chart shows the baseline alone. A negative balance describes a projected gap, never a confirmed stockout.

The tour pairs the original stock illustration with simple daily bars, purchasing arithmetic and a full-size link to the baseline chart. The only published capture is [the verified Phase 9.5 chart](../frontend/public/demo-coverage.png). It contains no account chrome or private metadata. Desktop and phone review covered 1440, 390 and 320 CSS pixels in both palettes. The compact disclosure label stays on one line at 320px. Browser checks do not replace manual screen-reader acceptance.
