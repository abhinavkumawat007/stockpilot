# Validate the Phase 1 foundation

Read AGENTS.md, PLAN.md and the product, design and architecture documents. Inspect the supplied dashboard image and existing code before editing.

1. Preserve credentials, local changes and database volumes. Use the existing npm lockfile. Verify setup against README.md.
2. Run lint, strict TypeScript, the production build and both Playwright suites. Check keyboard navigation, themes, protected routes and narrow screens.
3. Verify health, readiness, Alembic and pytest with PostgreSQL. Check denied origins and token failures. Keep business routes private and unimplemented.
4. Verify the publishable-key convention. Never print keys or callback codes. Keep test-provider results separate from real account verification. Obtain an authorized test inbox before sending email.
5. Record actual results and blockers in PLAN.md. Do not advance to Phase 2.
