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
| `text-display` | Fluid up to 70px | Home heading |
| `text-page` | 26–34px | Page title, capped at 30px on account screens |
| `text-section` | 17–18px | Section titles |
| `text-card-title` | 15px | Summary cards and empty states |
| `text-lead`, `text-body` | 16–18px, 15px | Introduction and body copy |
| `text-description`, `text-nav` | 14px, 13px | Secondary copy and navigation |
| `text-caption`, `text-eyebrow` | 12px, 11px | Captions and short section labels |
| `.metric` | 24–32px | Geist Mono with tabular numbers for quantities and currency |

Use Tailwind’s 4px spacing unit, 16px grid gaps and 22px default panel padding. Dashboard gutters scale from 20px to 46px. Use 6px inset, 8px control and 12px panel radii. Cards use `--shadow-card`. Reserve `--shadow-raised` for dialogs, the profile menu and account panels. The shared `--dots` texture fades away from text.

## Interaction and verification

- next-themes selects the root class before paint. Dark is the default. Persist explicit choices and follow OS changes in system mode. Test the first rendered canvas against the hydrated color after a reload.
- Use the 2px focus ring for keyboard navigation. The appearance fieldset accepts Tab and arrow keys. The mobile sheet traps focus while open and restores it on dismissal.
- Use 140ms control transitions and 180ms layout transitions. Reduced motion disables transitions, animations and the action arrow movement.
- The sidebar switches to a sheet at 980px. The home hero stacks at 740px and dashboard summary cards stack at 600px. Keep long labels legible and test down to 320px.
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

- `MetricCard` accepts a value, icon, signed percentage change, comparison, trend direction and sparkline slot. Zero is valid. Missing values display a dash with a reason and suppress trends. Loading renders `MetricCardSkeleton`.
- `ChartCard` accepts header actions, filters and child content without a charting dependency. It displays loading, error, empty or content in that order. Use `EmptyState` to explain missing inputs and `ErrorState` for failures. Supply a retry handler only when an operation can be repeated.
- Keep sample values out of the protected overview. Its metric and forecast panels explain the missing inputs. Connectivity badges reflect the existing service checks.
