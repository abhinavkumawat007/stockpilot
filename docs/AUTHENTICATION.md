# StockPilot authentication

## Hosted project status

Read-only checks on 2026-12-19 verified the configured hosted project and public JWKS endpoint.

| Setting | Current result |
| --- | --- |
| Google provider | Enabled (changed since the 2026-12-18 audit) |
| Email provider and signup | Enabled |
| Email ownership confirmation | Required (automatic confirmation disabled) |
| Public JWT signing keys | ES256 |
| Application Site URL and redirect allowlist | Awaiting project-admin confirmation |
| Custom SMTP, email templates and delivery | Awaiting project-admin confirmation and authorized delivery test |

The normal local API and frontend use the same Supabase project origin. Local SITE_URL is unset, so email/OAuth actions derive the callback from the initiating loopback origin. The hosted Site URL and redirect allowlist are separate provider settings. The public Auth endpoint exposes provider flags. The hosted redirect allowlist and SMTP configuration require project-admin access. The authenticated [Management API Auth configuration endpoint](https://supabase.com/docs/reference/api/v1-get-auth-service-config) requires Auth configuration read access. No management token or project-admin connection was available in this workspace. Google provider enablement alone leaves real consent, callback completion and identity linking to be verified with an authorized account.

## Configure Supabase and Google

Use the existing Supabase project. Keep the frontend publishable key and backend project origin as documented in the [README](../README.md#configuration).

1. In Supabase Authentication → Sign In / Providers, enable Email and keep **Confirm email** enabled. The application checks the public provider settings before signup and resend and refuses signup if auto-confirmation is enabled.
2. In Authentication → URL Configuration, set the development Site URL to `http://localhost:3000` and include `http://localhost:3000/auth/callback` in Redirect URLs. If using `127.0.0.1` locally, add its exact callback too. In deployment, set SITE_URL to the actual HTTPS application origin and include its exact callback. Avoid wildcards in production.
3. Open the Google provider in Supabase and copy the provider callback URL shown there. For a hosted project it has the form `https://<project-ref>.supabase.co/auth/v1/callback`.
4. In [Google Cloud Console](https://console.cloud.google.com/), select or create the Google project for StockPilot. Configure Google Auth Platform branding, support and developer contacts, and the appropriate audience. Add an authorized test Google account if the consent configuration is in testing. Request the standard identity scopes (openid, email and profile).
5. Under Google Auth Platform → Clients, create an OAuth client of type Web application. Add the exact app origins to Authorized JavaScript origins and paste the **Supabase provider callback URL** into Authorized redirect URIs. The app's own `/auth/callback` belongs in Supabase's redirect allowlist.
6. Paste the resulting Google client ID and secret into the Google provider settings in Supabase. Enable the provider and save. Keep the Google secret in Supabase. It does not belong in Next.js, backend or Git configuration.
7. Publish or verify the Google consent configuration as required for your intended audience. Use the official [Google provider setup](https://supabase.com/docs/guides/auth/social-sign-in/auth-google) and [redirect configuration](https://supabase.com/docs/guides/auth/redirect-urls) for dashboard-specific field names.

## Configure email delivery

In Supabase Authentication → Emails → Templates, keep Confirm signup using `{{ .ConfirmationURL }}` and its same-browser PKCE instructions. Replace **Reset password** with the [token-hash template](#cross-browser-password-recovery) below. See [Auth email templates](https://supabase.com/docs/guides/auth/auth-email-templates).

For production email delivery, provision a transactional SMTP service. Verify the sender domain and configure SPF/DKIM and DMARC according to that provider's instructions. Obtain the SMTP host, port, username, password, verified From address and sender display name. In Supabase Authentication → Emails → SMTP Settings, enable custom SMTP and save those fields. Keep credentials in Supabase, disable link rewriting/tracking for single-use auth links, and test delivery and expiry with an authorized inbox. Review project Auth rate limits against provider quotas. Supabase's default mail service is intended for limited testing with project team members and currently has a project-wide two-message hourly limit. [Custom SMTP setup](https://supabase.com/docs/guides/auth/auth-smtp), [Auth rate limits](https://supabase.com/docs/guides/auth/rate-limits).

The app applies a 60-second resend cooldown using an HttpOnly, SameSite=Lax cookie with Secure enabled outside loopback. It displays safe rate-limit errors. Supabase enforces the project's actual rate and per-user limits, including requests made outside the app or with a fresh browser. Review provider-side abuse controls before opening public signup. Server-action requests share the application's outbound network address unless a supported trusted forwarding configuration is explicitly deployed. CAPTCHA and distributed application-side limiting are deployment decisions requiring integration and testing.

## Cross-browser password recovery

The existing PKCE callback requires the browser that initiated an email request to retain its code verifier. To support independent browsers and devices, the dedicated `/auth/recovery` route exchanges the email's one-time token hash directly with Supabase using `verifyOtp({ token_hash, type: "recovery" })`. This follows the [Supabase documented PKCE/SSR password reset flow](https://supabase.com/docs/guides/auth/passwords?flow=pkce&queryGroups=flow). Signup and Google OAuth continue using their existing verifier-based callback. Previously sent PKCE recovery links can still use that callback in the original browser.

### Required manual setup

1. In the existing Supabase Dashboard, open **Authentication → Emails → Templates → Reset password**. Set the subject to `Reset your StockPilot password` and replace the body with the exact HTML below. Leave Confirm signup and the Google provider configuration unchanged.

```html
<h2>Reset your StockPilot password</h2>
<p>We received a request to reset the password for your StockPilot account.</p>
<p><a href="{{ .SiteURL }}/auth/recovery?token_hash={{ .TokenHash }}&amp;type=recovery">Reset password</a></p>
<p>This link can be used once. If you did not request a password reset, you can ignore this email.</p>
```

2. In **Authentication → URL Configuration**, set Site URL to the actual StockPilot application origin without a trailing slash. For this local setup use `http://localhost:3000`. Keep the exact `http://localhost:3000/auth/callback` in Redirect URLs for signup, Google and legacy recovery. If you use `127.0.0.1`, configure that origin and its callback consistently. For a hosted environment, use its real HTTPS origin in both Supabase Site URL and frontend SITE_URL, with the corresponding exact callback allowed. The new template links directly to `/auth/recovery` on Site URL, so the existing redirect allowlist is sufficient. The Google Cloud authorized redirect URI stays the Supabase provider callback.
3. Configure the server-only `STOCKPILOT_RECOVERY_SECRET` as 32 random bytes encoded in 64 hexadecimal characters. The local key was generated in the ignored `frontend/.env.local` with the project owner's permission. Preserve it across restarts. Generate a separate deployment key in the deployment secret manager and use the same value across frontend instances. Keep the variable private and outside browser configuration. If the local key is needed on a fresh checkout, the following command appends it only when the file exists and the variable is absent:

```bash
cd frontend
python3 - <<'PY'
from pathlib import Path
import os, secrets
path = Path(".env.local")
content = path.read_bytes()
if not any(line.strip().startswith(b"STOCKPILOT_RECOVERY_SECRET=") for line in content.splitlines()):
    with path.open("ab") as file:
        file.write((b"" if content.endswith(b"\n") else b"\n")
                   + b"STOCKPILOT_RECOVERY_SECRET=" + secrets.token_hex(32).encode() + b"\n")
    os.chmod(path, 0o600)
PY
```

4. Restart Next.js after configuration. Request a new recovery email after saving the template. Disable email link rewriting/tracking, and verify Supabase's configured email-token lifetime and rate limits. The hosted template and actual SMTP delivery require project-admin/browser verification. A missing signing key makes new recovery requests fail safely.

A token-hash link works in a browser with an independent cookie jar, including a logged-out browser. Opening the link on a physically separate device also requires that the configured Site URL is reachable from that device. A localhost address points to the device opening it. Use your deployed HTTPS app origin for cross-device use.

### Session and security behavior

Supabase validates token expiry, purpose and one-time consumption. The route accepts a single recovery token hash and fixed recovery type, verifies the returned signed JWT and confirmed user, and persists the standard SSR session cookies in the browser opening the link. Success returns a relative 303 redirect to `/reset-password`. Failure returns a safe recovery error. Redirects carry private/no-store and no-referrer headers. Next.js request logging excludes the recovery route as well as the PKCE callback. Configure any deployment reverse proxy, monitoring and SMTP link tracking to omit sensitive query strings. Keep token hashes, session cookies and reset links private.

The [Supabase Auth verify implementation](https://github.com/supabase/auth/blob/master/internal/api/verify.go) issues an OTP AMR for POST verification, including recovery. Ordinary OTP sign-ins must not gain reset authorization. After verifying the actual recovery exchange, StockPilot creates a short-lived HMAC-SHA256 recovery grant in a Secure-on-HTTPS, HttpOnly, SameSite=Lax cookie. Its signature binds the configured project, verified user subject, signed session identifier and absolute expiry. Both the existing reset page and password-update server action require this grant or a recent signed legacy PKCE recovery method, plus the authoritative confirmed identity. The grant expires 15 minutes after exchange, can survive token refresh in the same session and is cleared on password-update success, login or logout. Missing, tampered, expired or different-session grants fail closed. The grant contains an expiry and signature. Existing workspace ownership remains derived from the verified Supabase subject.

### Real-account verification

After changing the hosted template, use an authorized test account:

1. Log out, request a reset at `/forgot-password`, and receive the actual message.
2. Open its newest link in a fresh incognito window or separate browser profile. For a different physical device, use the reachable HTTPS origin. Confirm the browser reaches `/reset-password` with no token in the final URL.
3. Enter a new unique password and its confirmation within 15 minutes. Confirm the dashboard opens and the reset form is no longer authorized. Sign out and sign in using the new password. Observe the same workspace and existing inventory without making catalog edits.
4. Reopen the used link in another logged-out profile. Confirm the invalid/expired/used-link message and that the dashboard stays protected. For an expired-link test, use an authorized test link whose provider-configured lifetime has elapsed. Request a fresh email to recover.
5. Verify ordinary password login still cannot access the reset form and Google login continues to use its PKCE flow.

Report only pass/fail and sanitized error text. Actual hosted email delivery and cross-device browser acceptance remain pending until this manual setup and test are completed.

## Session and workspace boundaries

- Email signup and resend use the Supabase SDK's PKCE flow. Pending verification is an anonymous UI state, with a short-lived HttpOnly email/flow cookie and no account authorization. Signup never redirects into the dashboard if the provider unexpectedly returns a session.
- Google sign-in requests the supported browser OAuth flow with account selection. Next.js accepts only the configured Supabase authorize origin/path, stores the PKCE verifier using Supabase SSR cookies, and exchanges the returned code on the existing server callback. The callback ignores caller-controlled redirect destinations. Invalid, expired and canceled flows return to a relevant public auth screen.
- Login and callback validate signed claims and the provider's authoritative user record, including `email_confirmed_at`. The dashboard and inventory proxy independently verify the confirmed user. The API proxy also checks the verified subject matches the user and forwards the bearer server-side. Login, register, verification and recovery request pages redirect an established confirmed user to the dashboard. Reset requires a current session-bound recovery grant or a recent signed legacy recovery method.
- The existing FastAPI service verifies the Supabase issuer, audience, asymmetric signing key, token expiration and UUID subject, and scopes all workspace operations to that subject. The API trusts Supabase's issuance policy, so keeping Confirm email enabled is mandatory. The app trusts the provider's authoritative verified identity and retains the existing internal workspace model.
- Supabase supports automatic identity linking for verified matching email addresses under its provider policies. Returning users retain their Supabase subject and workspace. Distinct subjects remain isolated even if their displayed email strings match. Review [identity linking](https://supabase.com/docs/guides/auth/auth-identity-linking) before considering any explicit account-linking feature.
- The existing SSR session cookies retain Secure on HTTPS, SameSite=Lax and path=/, with session refresh handled by the proxy. Auth responses are private/no-store and the callback sets no-referrer. Keep third-party scripts, credential values and callback query strings out of logs. Sign-out clears the local session and requests revocation of its refresh token. A previously copied, unexpired bearer token remains usable against a stateless JWT verifier until its signed expiry, as described in [Supabase sign-out](https://supabase.com/docs/guides/auth/signout). Review the project JWT expiry policy in the provider dashboard. Recovery retains a 15-minute application authorization window.

## Test locally

Start the normal local Compose services and Next.js as documented in the README. For automated checks, the loopback test provider requires no real email, Google account or secrets.

```bash
cd frontend
npm run lint
npm run typecheck
npm run build
npm run test:e2e
npx playwright test --config tests/auth/playwright.config.ts auth/auth.spec.ts --browser webkit
```

For the disposable ES256 FastAPI/PostgreSQL integration suite, follow [the inventory test instructions](../README.md#test-the-inventory-workspace-end-to-end). The OAuth test checks that a return to the same subject preserves a product and workspace while a different subject with the same displayed email cannot read it.

### Live acceptance once configured

**Preparation.** Use a fresh browser profile, an authorized test inbox, and an authorized Google test account. Use a unique test password stored in your password manager. For existing-account verification, use an account you own and observe its workspace without editing records. Keep the regular signed-in browser separate. Review these settings in the existing hosted Supabase project before sending mail:

- Authentication → Sign In / Providers: Email enabled, Confirm email enabled, Google enabled.
- Authentication → URL Configuration: development Site URL `http://localhost:3000`, with the exact `http://localhost:3000/auth/callback` in Redirect URLs. If you also use the 127.0.0.1 origin, include its exact callback. The same origin must be used throughout each test.
- Authentication → Emails → SMTP Settings: confirm whether custom SMTP is enabled. Keep sender credentials private. Check Confirm signup for `{{ .ConfirmationURL }}`, apply the new [Reset password template](#cross-browser-password-recovery), and review the configured rate limits. With the built-in mail service, use only an authorized project-team inbox and respect its mail limit.

Keep the existing Compose volume and environment files. If the normal API is unavailable, use `docker compose ps` and `curl -fsS http://localhost:8000/api/v1/ready` to diagnose it. The audit verified the running API and database; start Next.js from `frontend` with `npm run dev` if necessary.

| Case | Actions and expected result |
| --- | --- |
| Signup and confirmation gate | Visit `http://localhost:3000/register`. Submit the authorized test inbox and a unique password (8–128 characters). Expect Check your email and a disabled resend countdown. In the same profile, visit `/dashboard` and `/dashboard/inventory`; both should require sign-in. Attempt the test account's correct email/password before confirmation once; expect a safe sign-in error. |
| Email verification and optional resend | Receive the actual message in the test inbox. If checking resend, wait for the displayed cooldown and provider rate limit, use `/verify-email` to request another message and use the newest link. Return to the requesting browser profile and open that link on the same device. Expect the callback to complete at `/dashboard`. Refresh and open Inventory. The test workspace should load and newly provisioned inventory should be empty. |
| Email login and logout | Sign out from the account menu. Revisit a protected URL and expect login. Sign in with the verified test inbox and password, refresh, and check that the same workspace loads. If testing replay, sign out and revisit the already consumed email link in the same browser. Expect the invalid/expired-link state and protected-route denial. |
| Google cancellation and login | With the test profile signed out, visit `/login` and choose Continue with Google. Use the provider's cancel control when available and expect a safe recoverable login error on return to the app. Retry, select the authorized Google test account and complete consent. Expect the app callback to return to the dashboard; refresh, open Inventory, sign out and repeat Google login. Confirm the same test workspace loads. |
| Google/email identity continuity | To test automatic linking, use a verified test email account whose address matches the authorized Google account. After successful email confirmation, record the workspace identifier privately from the same-origin `GET /api/inventory/workspace` response. Sign out, sign in with the matching Google identity, and compare the returned workspace identifier privately. Matching verified Supabase identities should preserve the workspace. Do not merge or delete accounts if the identifiers differ. |
| Password recovery | Sign out of the verified email test account. Visit `/forgot-password` and request a reset. Receive the actual reset email and open its newest link in a fresh independent profile. Expect `/reset-password`. Submit a new unique password and its confirmation within 15 minutes of recovery authentication. Sign out, verify the old password fails once and the new password succeeds. Revisit `/reset-password` after ordinary password login and confirm the reset form is unavailable. |
| Existing account preservation | Sign in using the existing authorized account in its usual browser. Open the dashboard and inventory, supplier and purchase-order pages. Verify known categories/products, stock, history and orders remain available with expected values. Refresh and compare privately. An existing workspace should retain its identifier; this check makes no catalog or purchasing writes. |

Use a single pending PKCE flow per browser profile because a newer auth request can replace the verifier for an earlier link. A provider quota or delivery failure is a pending test, so avoid repeated attempts when rate-limited. If Google or email delivery is unavailable, report the failing case and complete the independent read-only checks.

Record only pass/fail/pending per case and sanitized error text or endpoint/status. Keep all passwords, confirmation and recovery links, callback codes, cookies, Authorization headers, private workspace identifiers and provider credentials out of chat and screenshots. An authorized human must complete consent and inbox steps privately. Live acceptance requires these actual outcomes; local provider tests do not establish real delivery or consent.

## Verification results — 2026-12-19 final acceptance audit

| Check | Actual result |
| --- | --- |
| ESLint | Passed, existing TanStack React Compiler warning |
| Strict TypeScript and production build | Passed |
| Full Chromium frontend regression | 45 production and 51 local-provider/component checks passed |
| WebKit production regression | 45 passed |
| WebKit authentication and dashboard regression | 17 passed |
| Chromium inventory integration | 13 passed |
| WebKit inventory integration | 13 passed |
| Backend regression | 82 passed using current checked-out sources and disposable PostgreSQL |
| Normal local API | Compose services healthy; health and readiness passed; migration head `0004_purchasing` |
| Existing local business records | All 11 table record counts and aggregate fingerprints matched before and after the audit; Alembic revision identical |
| Git diff checks | Passed |

### Security and accessibility findings

The audited application validates confirmed provider identity and claims at login and callback, authorizes protected routes and verifies the subject at the inventory proxy and FastAPI boundary. Tests exercised successful PKCE exchange, forged destination parameters on a valid callback, private response and no-referrer headers, missing verifier, invalid/expired links, repeated confirmation URL after logout, denied unconfirmed identity, refresh, expiry, password recovery and logout. Both integration browsers verified that a returning OAuth subject retains its workspace and product, while a distinct subject with the same displayed email cannot access them. Backend tests cover tenant isolation and private responses across catalog, stock, supplier, purchasing and dashboard routes.

The previous WebKit reverse-Tab failure was reproduced. A minimal native HTML page reproduced the macOS WebKit link-traversal preference (Option+Tab and Option+Shift+Tab). Using that native traversal in the drawer exposed a second defect: Radix's regular Tab loop does not handle the modified Tab at the first and last controls. The targeted dashboard sheet handler now wraps modified Tab at those edges. The strengthened test passed in both browsers across all four implemented destinations, the brand link and the close control, including reverse and forward wraps, Escape dismissal, focus restoration on selection and focus transfer when widening. The shared dialog primitives and navigation destinations are retained.

All automated writes used isolated disposable PostgreSQL and loopback Auth fixtures. The real local database was accessed only through read-only transactions to compare the row counts and order-independent fingerprints across workspaces, catalog, balances, ledger, suppliers, orders, receipt records and their related line items. All 11 table fingerprints and the migration revision matched. Production credentials and hosted users were never modified. The prior render review and current width, focus and reduced-motion checks support the existing responsive design; complete manual screen-reader verification remains open.

### Live acceptance status

| Acceptance case | Status |
| --- | --- |
| Google provider enabled | Verified through public Auth settings |
| Email signup enabled and email confirmation required | Verified through public Auth settings |
| Correct hosted Site URL and allowed callback URLs | Pending project-admin confirmation |
| Custom SMTP and email-link template configuration | Pending project-admin confirmation |
| Real signup, receipt of confirmation email, resend and confirmation | Pending authorized browser and inbox test |
| Real Google consent, successful callback and identity linking | Pending authorized browser test |
| Real password recovery and logout | Pending authorized browser and inbox test |
| Hosted existing user identity and workspace read-back | Pending authorized existing-account check |

The project owner requested the secure procedure and deferred live-account checks. Real-account delivery and consent remain pending. The public provider flags confirm availability of configured methods, while the Management API or project dashboard is required for the private configuration fields. No project-admin connection was available to inspect the hosted account list. The [live acceptance procedure](#live-acceptance-once-configured) specifies the remaining checks. No new dependencies, migrations or backend/ML changes were required.

## Cross-browser recovery verification — 2026-12-19

| Check | Actual result |
| --- | --- |
| ESLint | Passed, existing TanStack React Compiler warning |
| Strict TypeScript and production build | Passed |
| Full Chromium frontend suite | 99 passed (45 production and 54 local-provider/component checks) |
| WebKit authentication/dashboard suite | 20 passed |
| Chromium inventory integration | 14 passed against isolated FastAPI/PostgreSQL |
| WebKit inventory integration | 14 passed against isolated FastAPI/PostgreSQL |
| Backend PostgreSQL regression | 82 passed with current checked-out sources |
| Recovery secret exclusion | 53 production client assets scanned, zero matches for the configured secret |
| Git diff checks | Passed |

The loopback provider fixture now mirrors Supabase's OTP AMR after token-hash recovery and models token expiry and one-time use. The focused browser cases verified successful recovery with and without initiating cookies, refresh of the signed session, the fixed redirect and response headers, password update, grant removal, server-action rejection of an ordinary session even with a copied grant, denial of ordinary OTP and expired signed grants, invalid purpose, malformed/expired/replayed tokens, and the legacy PKCE callback. Google OAuth and signup PKCE regressions passed. A new ES256 integration test verified that returning from recovery with a fresh cookie jar retains an existing workspace and product under the same verified subject. All automated writes used test-only identities and disposable PostgreSQL.

The local recovery signing key was generated with explicit permission, preserving every existing environment value. It remains in the Git-ignored local environment file with restricted permissions. The hosted Reset password template is administrator-only; the previous repository instructions used the default ConfirmationURL. Apply the exact replacement template and Site URL configuration above, then test using a new real email. Live SMTP delivery and physically separate device acceptance remain pending. Existing hosted user and inventory records were preserved by avoiding live mutations during this change.
