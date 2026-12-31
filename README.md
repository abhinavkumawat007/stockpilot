# StockPilot

**How much should a retailer reorder when stock is already on the way?**

StockPilot brings recorded stock, customer sales and supplier commitments together. A buyer can trace a suggested quantity back to the underlying records and compare delivery delays before placing an order manually.

[Product tour · local](http://localhost:3000/demo) · [Interactive sample calculator](http://localhost:3000/#demo) · [First product](#set-up-your-first-product) · [Architecture](docs/ARCHITECTURE.md) · [Verification](#tests-and-checks)

**Hosted application** — URL pending deployment and acceptance.

### A two-minute walkthrough

Run the frontend with `cd frontend && npm ci && npm run dev` from the repository root. Open **Product tour** from the public navigation. No credentials, API, database or research files are required for the tour. Use the six step buttons or Next and Back.

1. **Inventory and sales** — Track a product by SKU, record physical stock and distinguish missing sales days from verified zeroes.
2. **Forecast and policy** — Inspect a 28-day moving average, supplier lead time, review interval and fixed safety stock.
3. **Reorder and scenario** — Check incoming orders, minimums and pack rounding. Compare the baseline with higher sales, a delayed receipt and a hypothetical order. Both deliveries arrive within 28 days, so the delay affects timing while the extra sales and order change the ending balance.

The tour starts with 76 units and a confirmed delivery. **Try the sample calculator** opens a separate hands-on example with 120 units, a 48-unit buffer and no deliveries. Move the sliders to explore lead-time demand, then follow the supplier rules link back to the tour. Both examples use synthetic data and place no orders.

<details>
<summary>View the sample 28-day coverage chart</summary>

![Synthetic coverage example with 24 incoming units on day four, a first deficit on day 12 and a day-28 balance of −138 units](frontend/public/demo-coverage.png)

This isolated test capture shows a modeled supply gap. Actual shortages, backorders and lost sales are unknown.
</details>

### How the application works

The Next.js frontend uses Supabase for identity and a same-origin proxy for authenticated operations. FastAPI verifies the token and resolves workspace ownership before reading or writing PostgreSQL. The protected application supports inventory movements, suppliers, purchase orders and receipts, daily sales entry and CSV import, forecasts, policy approvals and read-only simulations.

The public tour uses fixed synthetic examples. The separate M5 research pipeline does not supply customer forecasts. MA(28) estimates recorded sales, which can be constrained by availability. It has no independent customer accuracy guarantee. Do not redistribute M5 files or derived research packages with the app. Follow the [source access and usage terms](docs/DATA_SCIENCE.md#download-the-official-files).

**Verification scope** — Production frontend, local-provider authentication and targeted WebKit checks cover the tour and protected routes. [Phase 9 integration results](docs/REPLENISHMENT.md#phase-96-integration-audit) document the earlier isolated PostgreSQL checks. Hosted acceptance and manual screen-reader testing remain pending.

## Requirements

- Node.js 22 LTS with npm. The lockfile pins Next.js 16, React 19, TypeScript, Tailwind CSS v4, next-themes, Geist, Lucide, Radix Dialog, the Supabase SDK and SSR helpers.
- Docker Engine or Docker Desktop with Docker Compose v2 or later for the default setup.
- Python 3.12 and PostgreSQL 17 for a container-free API. The backend uses FastAPI, Pydantic settings, SQLAlchemy, psycopg, Alembic, PyJWT and Uvicorn.
- A Supabase project with email/password enabled to use accounts. The public pages, system API and automated tests can run without live credentials.

## Local startup

From the repository root, start the API and database in one terminal.

```bash
docker compose up --build
```

Compose waits for PostgreSQL, runs `alembic upgrade head`, then starts Uvicorn. The named `pgdata` volume persists across restarts. Use `docker compose stop` to stop the services while retaining data. The defaults and loopback port mappings are for local development only.

In a second terminal, start the frontend. Skip the installation step if dependencies are already installed and current.

```bash
cd frontend
npm ci
test -f .env.local || cp .env.example .env.local
npm run dev
```

Open [StockPilot](http://localhost:3000), [Swagger](http://localhost:8000/docs) or [database readiness](http://localhost:8000/api/v1/ready). The frontend runs on the host for hot reloading.

## Configuration

Keep real configuration files out of Git. Edit the existing file if present. A copied template still needs real values for account access.

| File | Variables and purpose |
| --- | --- |
| `frontend/.env.local` | `NEXT_PUBLIC_API_URL` is the API origin without a path. The template uses the local API on port 8000. `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` identify the project. |
| Frontend server | `SITE_URL` is the canonical HTTPS origin on hosted deployments. Local email actions can derive the loopback origin. `STOCKPILOT_RECOVERY_SECRET` is a private random 32-byte hexadecimal signing key for password recovery grants. |
| Root `.env` for Compose | Set `SUPABASE_URL` to the same public HTTPS project origin used by the frontend. `SUPABASE_JWT_AUDIENCE` defaults to `authenticated`. The database password and CORS options are configured separately. |
| `backend/.env` for native execution | Set `DATABASE_URL` to a postgresql+psycopg URL with host and database. `CORS_ORIGINS` is a JSON array of explicit browser origins. `ENVIRONMENT` and `LOG_LEVEL` control validation and logging. |

The backend needs `SUPABASE_URL` for authenticated inventory, even when the frontend already has `NEXT_PUBLIC_SUPABASE_URL`. Use the public project origin in both settings. The API obtains the project's asymmetric signing keys from the public JWKS endpoint. Health and readiness remain public and check the API process and database connection. See the [inventory API contract](docs/INVENTORY_API.md).

After a checkout that adds API routes or migrations, or after setting `SUPABASE_URL`, rebuild the running API from the repository root. The API starts against the existing Compose PostgreSQL volume and applies pending migrations.

```bash
docker compose up -d --build --wait api
```

### Configure Supabase Auth

See the [authentication setup and acceptance guide](docs/AUTHENTICATION.md) for Google Cloud OAuth, verification resend, SMTP, provider rate limits and the live browser checklist. The 2026-12-19 read-only check confirms that Google OAuth and mandatory email confirmation are enabled. Live consent, redirect configuration and SMTP delivery remain subject to the acceptance checklist.

1. In the project's API settings, copy the project URL and **publishable** key into the frontend environment. The key must begin with `sb_publishable_`. Renaming a different key does not convert it. Never put a secret, service-role key, database password or JWT signing key into public configuration.
2. Enable the email provider and email confirmation. Set the development Site URL to `http://localhost:3000` and allow the exact redirect `http://localhost:3000/auth/callback`. For each deployed origin set its own SITE_URL and exact callback. Keep the signup confirmation template using `{{ .ConfirmationURL }}`. Apply the [token-hash Reset password template](docs/AUTHENTICATION.md#cross-browser-password-recovery) and configure the server-only recovery signing secret.
3. Restart Next.js after changing environment variables. Public values are included at build time, so rebuild for deployed changes.
4. Register with an authorized inbox and open the newest link in the same browser and device that requested it. This preserves the verifier used for the [PKCE exchange](https://supabase.com/docs/guides/auth/sessions/pkce-flow). Open the profile menu to sign out. To reset a password, request a link from the login page. After applying the recovery email template, open the newest link in any browser and use the form within 15 minutes of recovery authentication.

## Routes

| Route | Behavior |
| --- | --- |
| `/` | Product introduction, sample demo, registration, login and appearance |
| `/demo` | Public read-only product tour with synthetic examples |
| `/login`, `/register` | Email/password and Google OAuth (provider configuration required) |
| `/verify-email` | Anonymous verification-pending screen and confirmation-email resend |
| `/forgot-password`, `/reset-password` | Request recovery and choose a new password with a valid recovery session |
| `/auth/callback` | Server-side PKCE exchange for signup, Google and legacy recovery |
| `/auth/recovery` | Server-side one-time token-hash password recovery confirmation |
| `/dashboard` | Protected live inventory and purchasing overview, optional workspace guide, account menu and service refresh |
| `/dashboard/inventory` | Protected Products, Categories and History tabs with server-side filtering and pagination |
| `/dashboard/suppliers`, `/dashboard/purchase-orders` | Protected suppliers, product terms, draft orders, delivery posting and receipt history |
| `/dashboard/sales`, `/dashboard/forecasts` | Daily customer sales, CSV import, readiness and product forecasts |
| `/dashboard/replenishment` | Planning policies, reorder suggestions and read-only scenario comparisons |
| `/dashboard/settings` | Protected account and workspace information, browser appearance, password reset and sign-out |
| `/api/inventory/*` | Same-origin Next.js inventory proxy using the current session |
| `GET /api/v1/health` | Process health, independent of the database |
| `GET /api/v1/ready` | PostgreSQL connectivity, HTTP 503 on failure |
| `/api/v1/workspace`, `/api/v1/categories`, `/api/v1/products` | Authenticated workspace provisioning and catalog operations. See the [endpoint list](docs/INVENTORY_API.md#endpoints). |
| `/api/v1/movements`, `/api/v1/products/{product_id}/movements`, `/api/v1/products/{product_id}/opening-stock` | Authenticated history and stock posting. See the [movement contract](docs/INVENTORY_API.md#stock-movements). |
| `/api/v1/suppliers`, `/api/v1/purchase-orders` | Authenticated procurement and receipt endpoints. See the [purchasing contract](docs/INVENTORY_API.md#suppliers-and-purchase-orders). |
| `GET /api/v1/dashboard/overview` | Authenticated current operational snapshot and recent movements. See the [overview contract](docs/INVENTORY_API.md#dashboard-overview). |
| `/docs`, `/openapi.json` | FastAPI Swagger UI and API schema |

## Set up your first product

After signing in, open **Workspace guide** on the overview. Your account opens its own workspace automatically. The guide is optional and never blocks navigation.

1. In **Inventory**, create or choose a category and add a product with its SKU and base unit. Choose **Initialize stock** in the product actions when you have a count. Unknown stock and a confirmed zero are different.
2. In **Suppliers**, add a supplier and use **Associate product** to set lead time and minimum quantity. Use **Purchase Orders** for actual orders and deliveries. An open order is optional.
3. In **Sales History**, record or import genuine daily customer sales. Select a product and completed UTC date to review coverage. For a ready window, open **Demand Forecasting** and select the same product and date.
4. From the forecast details, open **Check current replenishment readiness**. Planning always uses the current window, even after inspecting a historical forecast. Resolve blockers and review the supplier policy before approving it. Only attest to no reservations if true. Review suggestions and test scenarios without submitting an order.

The overview can identify an empty active catalog and missing counts. Sales coverage and policy eligibility are checked separately for each product. The public sample demo never supplies workspace data.

## Run without Docker

Start a native PostgreSQL service. For a new installation, use a local PostgreSQL administrator to create a dedicated role and database. Skip creation for an existing setup. Choose a password at the prompt.

```bash
createuser --pwprompt stockpilot
createdb --owner=stockpilot stockpilot
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
test -f .env || cp .env.example .env
```

Edit `backend/.env` to match the native host, role and database. URL-encode special characters in the password. Then run the following from the activated environment.

```bash
alembic upgrade head
alembic current
uvicorn app.main:app --reload --no-access-log
```

The frontend commands are the same. On Windows, activate with `.venv\Scripts\Activate.ps1`. To use only the database container, run `docker compose up -d db` from the repository root in place of starting native PostgreSQL.

## Record stock

Use **Inventory → Products → ⋯ → Delete product** and type the exact SKU for irreversible removal. This removes stock balances, standalone movements and supplier links. [Protected history](docs/INVENTORY_API.md#irreversible-product-removal) keeps a logically deleted product and reserves its SKU. Resolve pending deliveries first. Archive is reversible. Upgrade the API to Alembic revision `0008_product_deletions` before using the updated client.

In Inventory, use a product's row actions to initialize stock from a counted quantity. Enter zero when the count confirms there is no stock. After initialization, use Receive, Ship or Adjust stock. Adjustments require a reason. The dialog previews the expected balance and the server checks the current balance when posting. Use History to inspect confirmed movements, or open it from product details to see that product's records. Review History before entering a new movement if a previous response was interrupted.

## Verify purchasing in the local workspace

1. Sign in at `http://localhost:3000` with your configured Supabase account. For a controlled test, create a test product in Inventory and initialize its balance from a known opening count.
2. In Suppliers, choose **Add supplier** and enter a unique test name. Open **Associate product** for that supplier. Select the test product and optionally record the vendor reference, lead time, minimum and decimal cost.
3. In Purchase Orders, create a draft with that supplier, a unique reference and one currency. Add a line for five units of the test product at an agreed test price. Save, reopen the draft to review its total, and choose **Submit order**. Check that Inventory still shows the opening count.
4. Open the order and choose **Receive delivery**. Enter two units and confirm. Verify the order is **Partially received**, shows three outstanding units, and Inventory increased by two. Receive the remaining three and verify the status is **Received**.
5. Reload and reopen the order. Check both receipts and their linked movement IDs, then verify matching movements and the final total in Inventory History.

To check cancellation, submit a separate test order, receive some units and select **Cancel outstanding**. Check that those received units stay in stock. See the [state transition and reconciliation rules](docs/INVENTORY_DATABASE.md#supplier-and-purchasing-records).

### Verify the live dashboard in the local workspace

1. Rebuild the API with `docker compose up -d --build --wait api` from the repository root. Verify readiness and `alembic current` as described below.
2. Sign in with your configured Supabase account and open `/dashboard`. Check the current snapshot timestamp, Products count and recorded stock grouped by base unit. For mixed units, open **Unit totals**. A missing balance is shown as unknown.
3. Compare Low stock and the health distribution with active products in Inventory. A positive known balance at or below its known threshold is low stock. Zero stock is out of stock. Missing balances and positive balances without thresholds are unknown. Open orders counts issued orders with outstanding quantities.
4. Check the latest five recorded movements against Inventory History. **View history** opens that tab directly. After ordinary inventory or purchasing work, revisit the overview or use **Refresh overview** to fetch a new snapshot.

These checks can be completed with existing workspace records. Historical comparisons, Demand Intelligence, Stockout Risk and Replenishment Insights remain deferred pending the necessary supporting data and models. See the [dashboard definitions](docs/INVENTORY_API.md#dashboard-overview).

### Phase 5.7 local acceptance

The security and integration audit uses isolated PostgreSQL with locally signed test identities. To complete the remaining hosted-account acceptance, sign in with your configured Supabase account and visit the Overview, Inventory, Suppliers and Purchase Orders pages. Refresh the overview and compare its counts, recorded quantities by unit, classification coverage, outstanding orders and activity with your existing records. Check that the History tab and available supplier and order details load, that sign-out returns to sign-in, and that protected pages require a new sign-in. These checks require no new business records. Any further hosted-account write verification requires explicitly authorized test records or ordinary business operations.

The normal development stack was rebuilt with its original volume and credentials. Alembic remains at `0004_purchasing`. See the [security audit and deployment boundaries](docs/ARCHITECTURE.md#phase-57-security-and-integration-audit) and [data science handoff](docs/ARCHITECTURE.md#data-science-handoff).

## M5 local research setup

Phase 6.1 establishes a separate local environment for dataset inspection. Complete the [official M5 acquisition steps](docs/DATA_SCIENCE.md#download-the-official-files) and accept Kaggle's noncommercial research and data-access terms before placing the CSVs in `data/raw/m5-forecasting-accuracy/`. All five CSVs were acquired and verified on December 18, 2026, and Phase 6.1 acceptance checks passed. The inspection code and tests run independently of the inventory API and database.

From the repository root, use the tested Python 3.14.2 research environment. The application backend continues to use its own dependencies.

```bash
python3 -m venv ml/.venv
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m pytest ml/tests -q
```

The complete **development-only** workflow is now available under [Phase 6.6](#run-the-complete-development-only-research-pipeline). The original acquisition inspection included evaluation observations to establish the sealed holdout. Retain its existing report as the verified source fingerprint reference. Use the integrated development-only command for current research.

The inspector streams wide sales rows and weekly price records, fingerprints local inputs and records deterministic product/store subset selections. See the [data science report](docs/DATA_SCIENCE.md) for provenance, findings, configurable parameters and memory considerations. Raw research files, generated data, reports and research credentials stay outside version control.

### Phase 6.2 preprocessing

The original Phase 6.2 run prepared separate development and holdout files during initial acquisition. Preserve those artifacts. For new cohorts and reproducible development preprocessing, use the Phase 6.6 command below, which inspects only the validation sales, calendar and prices and creates a development partition.

The default 20-series preparation produces `data/processed/m5-prepared/development/sales.parquet` with 38,260 daily observations and `data/processed/m5-prepared/holdout/sales.parquet` with the 560 additional evaluation observations. Future development must load the explicit development file path. Preserve later observations separately until the appropriate evaluation phase. Both files retain typed dates, exact decimal prices, nullable event/price fields and source identifiers. The manifest contains source fingerprints, processing settings, output schema, counts, coverage and output fingerprints.

Repeat the preprocessing command to verify reproducibility against the existing artifacts. Different subsets or processing parameters should use a new output directory. See [Phase 6.2 normalization and validation](docs/DATA_SCIENCE.md#phase-62--cleaning-normalization-and-validation) for actual measurements, detailed validation rules and a configurable larger-subset command.

### Explore the prepared M5 development history

Phase 6.3 analyzes the existing 20-series development Parquet with its verified preprocessing manifest. The command creates descriptive sales, seasonality, intermittency, selling-price and calendar reports and nine charts in the ignored `data/reports/m5-eda/` directory. It leaves the raw sources and evaluation holdout untouched.

```bash
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m ml.m5.eda --prepared-dir data/processed/m5-prepared --output-dir data/reports/m5-eda
ml/.venv/bin/python -m pytest ml/tests -q
```

For the educational notebook, install the optional pinned Jupyter environment and open an ignored working copy so executed cell outputs stay outside Git.

```bash
ml/.venv/bin/python -m pip install -r ml/requirements-notebook.txt
cp ml/notebooks/m5-eda.ipynb data/reports/m5-eda-notebook.ipynb
ml/.venv/bin/jupyter notebook data/reports/m5-eda-notebook.ipynb --ip=127.0.0.1
```

See [Phase 6.3 exploratory analysis](docs/DATA_SCIENCE.md#phase-63--exploratory-data-analysis) for verified subset findings, statistical definitions, local charts, reproducibility and performance measurements. The analysis describes observed sales only; forecasting and feature engineering are deferred.

### Generate leakage-safe daily features

Phase 6.4 builds the feature artifact from the verified development Parquet only. It preserves every original target row and includes calendar, prior-day sales lags, trailing rolling statistics, intermittent-sales history and strictly historical price features. Warm-up and unavailable values remain null. The typed manifest specifies each feature's information availability and lookback.

```bash
ml/.venv/bin/python -m ml.m5.features \
  --prepared-dir data/processed/m5-prepared \
  --output-dir data/processed/m5-features
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

The default run creates `data/processed/m5-features/features.parquet` and `manifest.json`, with 38 generated features for all 38,260 development observations. Repeat the command to verify identical output bytes. To configure day-based lag and rolling windows, use `--lags` and `--windows` with a separate output directory. See [Phase 6.4 feature definitions and verification](docs/DATA_SCIENCE.md#phase-64--leakage-safe-time-series-features) for exact formulas, missingness, measurements and multi-step forecasting boundaries.

### Prepare fixed-origin temporal backtests

Phase 6.5 defines three expanding-window, 28-day development-only folds with origins at `d_1829`, `d_1857` and `d_1885`. The pipeline verifies the original development and feature artifacts, retains training observations through each origin, and constructs forecast-date inputs from deterministic calendar fields and training-known static metadata. Validation targets are accessed separately for later scoring. Precomputed future sales lags, rolling statistics, selling prices and unverified schedules are excluded from the prediction inputs.

```bash
ml/.venv/bin/python -m ml.m5.backtest \
  --prepared-dir data/processed/m5-prepared \
  --feature-dir data/processed/m5-features \
  --output-dir data/processed/m5-backtest
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

The generated `data/processed/m5-backtest/folds.json` contains compact training and validation row ranges and fold-scoped preprocessing information; `manifest.json` records source checksums, availability contracts, schemas, evaluation definitions and output checksum. Each validation window contains 560 targets (20 series × 28 days), and no fold data is duplicated on disk. Repeat the command to verify identical output. See [Phase 6.5 temporal backtesting](docs/DATA_SCIENCE.md#phase-65--temporal-splitting-and-leakage-safe-preprocessing) for the Python model-input interface, metric definitions, actual verification and resource measurements.

### Run the complete development-only research pipeline

Phase 6.6 integrates development inspection, preprocessing, feature engineering and fixed-origin backtest validation. The original 20-series artifacts remain in place; the integrated workflow publishes separate atomic, Git-excluded bundles. The reference inspection verifies the fingerprints of the official acquired development sources.

```bash
# Original 20-series cohort, independently reproduced
ml/.venv/bin/python -m ml.m5.pipeline --cohort lightweight --reference-inspection data/reports/m5-inspection.json

# Frozen 100-series stratified diagnostic cohort
ml/.venv/bin/python -m ml.m5.pipeline --cohort diverse --series-count 100 --seed 0 --reference-inspection data/reports/m5-inspection.json

ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

The commands generate `data/processed/m5-pipeline-lightweight/` and `data/processed/m5-pipeline-diverse/`. Each includes a source inspection, typed development Parquet, 38 generated features with their manifest, three expanding-window fold definitions and a pipeline lineage manifest. The diverse cohort spans all ten stores, all three categories and seven departments. Both cohorts use identical forecast origins and 28-day horizons. Their model results must be labeled separately.

Re-run the same command to reproduce all output checksums; changed input fingerprints, parameters, missing files or conflicting artifacts fail validation. `--data-dir`, `--output-dir`, `--series-count`, `--seed`, chunk-size options and `--batch-series` allow explicitly configured runs. Use a new output directory for a different configuration. The optional `--eda` flag generates the existing report and charts within a separate bundle; for example:

```bash
ml/.venv/bin/python -m ml.m5.pipeline --cohort lightweight --reference-inspection data/reports/m5-inspection.json --eda --output-dir data/processed/m5-pipeline-lightweight-eda
```

The integrated pipeline leaves the evaluation sales files sealed. See [Phase 6.6 pipeline audit and handoff](docs/DATA_SCIENCE.md#phase-66--end-to-end-development-pipeline-and-final-audit) for lineage, measured cohort results, forecast-origin availability, validation protocol and the research-use restrictions. The original full acquisition inspection and full preprocessing commands documented historically in Phase 6.1–6.2 include the evaluation source and are archival workflows.

### Evaluate transparent 28-day baselines

Phase 7.1 evaluates four fixed-origin observed-sales baselines against the two frozen Phase 6 bundles: naïve, seasonal naïve with period seven, seven-day moving average and 28-day moving average. Each method forecasts all 28 dates from its origin's sales history before the separate validation labels are loaded. Feature files and cohort identities remain unchanged.

```bash
ml/.venv/bin/python -m ml.m5.baseline_evaluation --cohort lightweight
ml/.venv/bin/python -m ml.m5.baseline_evaluation --cohort diverse
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

Private Git-excluded experiment artifacts are saved to `ml/artifacts/m5-baselines/lightweight/` and `ml/artifacts/m5-baselines/diverse/`. Each contains versioned scored predictions, aggregate/fold/horizon/series metric CSVs, forecast comparison plots, the deterministic manifest and independent variable execution telemetry. The same 1,680 lightweight or 8,400 diverse validation labels are scored per method. Repeated execution compares deterministic checksums. See [Phase 7.1 baseline results](docs/DATA_SCIENCE.md#phase-71--fixed-origin-baseline-forecasting-and-evaluation) for actual performance, precise metric definitions and the information availability requirements for later forecasting models. The final holdout is sealed and the results are private research artifacts.

### Train the fixed-origin direct LightGBM model

Phase 7.2 uses the isolated research environment, the two frozen Phase 6.6 cohort bundles and the unchanged Phase 7.1 baseline experiments. Install the native macOS OpenMP runtime if it is missing, then install the updated pinned ML requirements. The default training configuration uses a deterministic eight-day origin stride and 120 boosting rounds per global cohort/fold model, with no scored-window early stopping.

```bash
# macOS with Homebrew, if libomp is not already installed
brew install libomp
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m ml.m5.lightgbm_evaluation --cohort lightweight
ml/.venv/bin/python -m ml.m5.lightgbm_evaluation --cohort diverse
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

Each command stores three native LightGBM text models, 28-step predictions, pooled/fold/horizon/series comparisons with the original baselines, feature importances, charts, a deterministic experiment manifest and separate runtime telemetry under `ml/artifacts/m5-lightgbm/<cohort>/`. The fixed-origin input uses historical sales and prior recorded price information only, together with deterministic target-date calendar and horizon features. Both prediction counts match Phase 7.1 (1,680 and 8,400). The measured validation MAE is 1.774 on lightweight and 1.022 on diverse, with respective MA(28) reference MAEs of 1.585 and 1.045. See [Phase 7.2 performance and leakage checks](docs/DATA_SCIENCE.md#phase-72--lightgbm-direct-multi-horizon-forecasting) for formulas, full results, measured resource usage and the transparent mixed comparison. The final holdout remains sealed.

### Compare direct and recursive LightGBM

Phase 7.3 uses the same pinned ML environment and the two frozen development cohorts. Train one global one-day regression model per fold and recursively forecast all 28 dates from the original origin. The earlier baseline and direct experiment manifests must be present and byte-identical to the pinned references.

```bash
ml/.venv/bin/python -m ml.m5.recursive_evaluation --cohort lightweight
ml/.venv/bin/python -m ml.m5.recursive_evaluation --cohort diverse
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

Each experiment publishes three native models, predictions, six-model pooled/fold/series/horizon and seven-day horizon-group metrics, strategy comparisons, charts and a deterministic manifest under `ml/artifacts/m5-lightgbm-recursive/<cohort>/`. Repeating the commands validates identical deterministic outputs and refreshes the separate `execution.json` timing record. The CLI accepts `--bundle-dir`, `--baseline-dir`, `--direct-dir` and `--output-dir` for separate copies of the pinned inputs and experiment outputs. See [Phase 7.3](docs/DATA_SCIENCE.md#phase-73--direct-vs-recursive-multi-step-forecasting) for the measured comparison, feature contract and limitations. The final M5 evaluation holdout remains sealed.

### Audit and compare the six forecast models

Phase 7.4 validates the frozen Phase 7.1–7.3 prediction artifacts against the two normalized development cohorts and publishes independent rankings, all 15 paired comparisons, historical intermittency diagnostics and resource measurements. The lightweight run optionally includes a supplemental matched-origin, shared-feature recursive experiment using the original direct model as reference.

```bash
ml/.venv/bin/python -m ml.m5.model_comparison --cohort lightweight --matched
ml/.venv/bin/python -m ml.m5.model_comparison --cohort diverse
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

Read the private generated `report.md`, metric CSVs and comparison charts in `ml/artifacts/m5-model-comparison/lightweight-matched/` and `ml/artifacts/m5-model-comparison/diverse/`. The matched model has its own subdirectory and never overwrites an earlier experiment. Both bundles are deterministic apart from separately recorded resource measurements. See [Phase 7.4](docs/DATA_SCIENCE.md#phase-74--comprehensive-forecast-comparison-and-backtesting-audit) for measured rankings, fairness limitations and the Phase 7.5 handoff.

### Run the bounded direct LightGBM hyperparameter search

Phase 7.5 uses the original 100-series diverse development cohort, the frozen Phase 7.2 direct feature schema, three fixed folds and eight-day training-origin stride. The deterministic search starts with the original control and evaluates up to 18 candidates by pooled development MAE. It locks the selected configuration before evaluating the separate 20-series lightweight diagnostic.

```bash
ml/.venv/bin/python -m ml.m5.hyperparameter_search
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

Rerun the same search command to resume. Completed trials are verified and reused without fitting again. Interrupted unpublished trials are retried, and failed trials retain explicit failure records. The default output is `ml/artifacts/m5-hyperparameter-search/direct-v1/`. For another explicitly separate experiment, use `--trials`, `--seed`, `--threads` and a new `--output-dir`; the existing output rejects changes to the experiment configuration or input fingerprints. Read `summary/report.md`, `summary/rankings.csv`, `summary/comparison_deltas.csv`, `selected.json`, the trial manifests and execution records. See [Phase 7.5](docs/DATA_SCIENCE.md#phase-75--lightgbm-hyperparameter-optimization-and-experiment-tracking) for measured results and selection limitations.

### Audit and load the final development forecasting package

Phase 7.6 retains MA(28) as the provisional simple-model champion and optimized direct LightGBM trial 13 as the leading research challenger. Verify all original experiments, fit the final development-only challenger through d_1913 and reproduce its versioned package.

```bash
ml/.venv/bin/python -m ml.m5.final_model --audit-only
ml/.venv/bin/python -m ml.m5.final_model
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
```

Read `ml/artifacts/m5-final/development-v1/selection_decision.md` and `model_card.md`. The package includes the native model, baseline configuration, complete evidence tables, manifest, input/output contracts and future holdout protocol. Its manifest SHA-256 is `9454342292561f929c13a7e06c239c80e5a9d237a59870c3ce5682156ca21164`. The final model's verification forecasts are unscored; the separate evaluation labels remain sealed.

For an already-authorized local history JSON, run the offline research interface:

```bash
ml/.venv/bin/python -m ml.m5.final_inference --input /path/to/authorized-history.json
ml/.venv/bin/python -m ml.m5.final_inference --input /path/to/authorized-history.json --strategy direct \
  --manifest-sha256 9454342292561f929c13a7e06c239c80e5a9d237a59870c3ce5682156ca21164
```

The JSON contains series/item/store identifiers, optional category/department, forecast origin, calendar history length, and dated integer or null sales observations with optional decimal-string selling prices. See [Phase 7.6](docs/DATA_SCIENCE.md#phase-76--final-forecasting-model-selection-reproducible-artifacts-and-ml-audit) for the exact contract, missing-data/fallback behavior, measured resource costs, licensing constraints and Phase 8 authorization handoff. The artifact is for private M5 research and is separate from the operational API.

### Record customer sales and check forecast readiness

Sign in and open **Sales History** at `/dashboard/sales`. Choose an existing catalog product and a completed UTC date, record customer sales and explicitly attest complete coverage where appropriate. For CSV import, download the empty template, use the product IDs and base units shown by the selector, preview the rows and confirm the atomic commit. A correction appends a new revision. Explicit zeros are preserved and missing dates remain unknown. The readiness card evaluates the selected product's trailing 28 consecutive dates and distinguishes owner-attested coverage from legacy recorded verification. The authenticated MA(28) endpoint now serves eligible products on demand. See the [Phase 8.3 contract](docs/FORECASTING.md#phase-83--on-demand-customer-ma28).

Phase 8.2 adds migration `0006_sales_ingestion`. To upgrade a local installation, update the API service with `docker compose up -d --no-deps --build api`, preserving the database volume. See [Forecasting foundation](docs/FORECASTING.md#phase-82--recording-and-import) for the exact CSV schema, private API, correction and retry semantics, coverage policy and isolated tests. The M5 research and operational customer domains remain separate.

### View demand forecasts

Open [Demand Forecasting](http://localhost:3000/dashboard/forecasts) after signing in. Choose an active product and a completed UTC date. The page displays real MA(28) expected sales and recent sales history when all 28 dates qualify. Otherwise it explains the coverage gaps and links to Sales History. No research model or sample data is needed. The dashboard requests a single history and forecast snapshot. After updating the API, run `docker compose up -d --no-deps --build api` before opening the new client. See [audit results and verification](docs/FORECASTING.md#phase-86--final-integration-audit).

### Verify the research challenger

Customer requests default to MA(28). An explicit `strategy=lightgbm` on the same forecast endpoint returns the [unavailable contract](docs/FORECASTING.md#phase-84--controlled-challenger) and a separate sales-readiness result. No configuration flag enables customer LightGBM inference.

Only authorized M5 researchers with the existing Phase 7.6 development package, prepared development history and pinned ML environment should run this command from the repository root.

```bash
ENVIRONMENT=research STOCKPILOT_M5_RESEARCH=1 OMP_NUM_THREADS=2 ml/.venv/bin/python -m ml.m5.challenger
```

Keep these variables scoped to the command. The verifier performs two native loads and compares predictions with the saved development reference. It accepts no input paths, writes no predictions and needs no application credentials. See [feature compatibility and focused tests](docs/DATA_SCIENCE.md#phase-84--challenger-compatibility).

### Configure replenishment inputs

Phase 9.2 adds `0007_replenishment_policy` with no backfill or new credentials. With the local database running, use `docker compose up -d --no-deps --build --wait api` and `docker compose exec -T api alembic check`. Keep the existing PostgreSQL volume.

The authenticated owner can inspect `GET /api/v1/replenishment/readiness?product_id=<uuid>`, review dated supply at `/inbound` and read or approve a versioned supplier policy via GET or PUT at `/policies` under the same prefix with the same query. The [planning contract and verification commands](docs/REPLENISHMENT.md) cover the typed same-origin client, reservations, required fields, conflicts and benchmarks. Phase 9.3 adds read-only `GET /api/v1/replenishment/recommendations?product_id=<uuid>` and `planning.recommendation(productId)` through the inventory proxy. No additional migration is needed.

An explicit calendar-day policy with known stock, approved no-reservations assumption, reconciled supply and sufficient verified history can produce a periodic-review quantity. Read [the calculation and timing assumptions](docs/REPLENISHMENT.md#phase-93-periodic-review) before interpreting it. A blocked or unavailable quantity is null. Only `ready_no_order_needed` means zero. Approval and simulation never place orders.

### Replenishment Intelligence

Use **Replenishment** in the sidebar or command palette, or open [the local dashboard](http://localhost:3000/dashboard/replenishment). Search for an active product by name or SKU. The inventory coverage disclosure also links directly to that product. Follow the checklist to verify stock, sales, supplier terms and dated deliveries. Under **Planning policy**, review the supplier, calendar basis, interval, fixed buffer, multiple and reservation treatment before explicitly approving a revision. Only attest to no reservations when true.

Read the [decision and scenario guide](docs/REPLENISHMENT.md#phase-95-replenishment-intelligence) before acting. Compare up to three unsaved scenarios per run. Refresh when operational records change. Negative projections indicate conditional coverage gaps. Actual stock stays unchanged. No new environment variables or schema changes are needed beyond Phase 9.2. Rebuild the local API above for the latest response fields.

See the [Phase 9.6 audit](docs/REPLENISHMENT.md#phase-96-integration-audit) for local verification and performance measurements. Hosted-account and manual screen-reader acceptance remain pending.

### Compare 28-day stock coverage

In **Inventory → View details → 28-day stock coverage**, review the baseline, change expected sales, delay one scheduled receipt or try a hypothetical order. Reset returns to current evidence. This requires the approved calendar-day policy, reconciled dated supply and eligible sales described above. The [coverage contract](docs/REPLENISHMENT.md#phase-94-deterministic-coverage) explains the required inputs, exact fractions and conditional balances after a modeled deficit.

GET `/api/v1/replenishment/exposure` and POST `/api/v1/replenishment/simulations` both require a single `product_id` query parameter. The comparison POST is read-only. No new environment variables or migration are needed.

## Tests and checks

From the frontend directory, build before testing. The public suite starts the production server on 3100. The account suite starts a separate Next development server on 3101 and a test-only loopback Auth provider on 54321. It uses the installed Supabase clients and exercises cookies and code exchange without sending email.

```bash
npm run lint
npx tsc --noEmit
npm run build
npx playwright install chromium
npm run test:e2e
```

With Chrome installed, skip the Chromium download and run `PLAYWRIGHT_CHANNEL=chrome npm run test:e2e`. Use `npm run typecheck` for the equivalent strict TypeScript check. The existing ESLint 9 release is deprecated. Keep it until the React and import plugins support a tested upgrade.

From an activated backend environment run `python -m pytest`. Alternatively, the following commands run Python 3.12 tests in a disposable image and check the running Compose services from the repository root.

```bash
docker build --target test -t stockpilot-api-test ./backend
docker run --rm stockpilot-api-test python -m pytest
docker compose config --quiet
docker compose ps
docker compose exec -T api alembic current
docker compose exec -T api alembic check
curl -fsS http://localhost:8000/api/v1/health
curl -fsS http://localhost:8000/api/v1/ready
```

The inventory integration tests run when `INVENTORY_TEST_DATABASE_URL` points to the disposable loopback database described in the [inventory database design](docs/INVENTORY_DATABASE.md#migration-and-tests). GitHub Actions uses npm ci and runs frontend checks, Playwright, pytest and migrations against an isolated PostgreSQL service. It does not deploy. See [PLAN.md](PLAN.md) for verification status.

### Test the inventory workspace end to end

The dedicated browser suite sends real requests through Next.js and FastAPI to a disposable PostgreSQL 17 database. The loopback Auth fixture issues short-lived test credentials and signed ES256 tokens. The FastAPI test launcher supplies the corresponding public signing key. The browser suite uses ports 3101, 54321 and 8105, so run it separately from the account suite.

From the repository root, build the existing test image and start the disposable services. The database container stores its data in temporary memory and publishes only the test API port. Keep the test key inside the temporary directory.

```bash
docker build --target test -t stockpilot-api-test ./backend
inventory_fixture_dir=$(mktemp -d)
node frontend/tests/inventory/fixture-keys.mjs "$inventory_fixture_dir"

docker run --rm -d --name stockpilot-53-e2e-db -p 127.0.0.1:8105:8105 \
  --tmpfs /var/lib/postgresql/data -e POSTGRES_DB=stockpilot_inventory_e2e \
  -e POSTGRES_USER=stockpilot -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine
docker exec stockpilot-53-e2e-db pg_isready -h 127.0.0.1 -U stockpilot -d stockpilot_inventory_e2e
```

Once PostgreSQL reports readiness, run the API in one terminal.

```bash
COPYFILE_DISABLE=1 tar -C backend -cf - app migrations alembic.ini tests/inventory_e2e_server.py |
  docker run --rm -i --name stockpilot-53-e2e-api --network container:stockpilot-53-e2e-db \
    -e ENVIRONMENT=test -e DATABASE_URL=postgresql+psycopg://stockpilot@127.0.0.1/stockpilot_inventory_e2e \
    -e SUPABASE_URL=https://inventory-fixture.example.test \
    -e CORS_ORIGINS='["http://127.0.0.1:3101"]' \
    -e INVENTORY_E2E_PUBLIC_JWK="$(cat "$inventory_fixture_dir/public.jwk")" \
    -e INVENTORY_E2E_ZERO_SUBJECT="$(cat "$inventory_fixture_dir/zero-subject")" \
    stockpilot-api-test sh -ec 'mkdir /tmp/e2e; tar -xf - -C /tmp/e2e; cd /tmp/e2e; alembic upgrade head; PYTHONPATH=. python tests/inventory_e2e_server.py'
```

In the browser-test terminal, use the same path for `inventory_fixture_dir`.

```bash
cd frontend
npx playwright install chromium webkit
export INVENTORY_E2E_KEY_FILE="$inventory_fixture_dir/private.jwk"
export INVENTORY_E2E_ZERO_SUBJECT="$(cat "$inventory_fixture_dir/zero-subject")"
npx playwright test --config tests/inventory/playwright.config.ts --browser chromium
npx playwright test --config tests/inventory/playwright.config.ts --browser webkit
# Optional isolated Phase 9.5 dashboard captures, before stopping the test services
INVENTORY_E2E_CAPTURE_DIR="$PWD/../test-results/phase95" CAPTURE_REPLENISHMENT=1 \
  npx playwright test --config tests/inventory/playwright.config.ts --browser chromium replenishment.spec.ts
docker stop stockpilot-53-e2e-api stockpilot-53-e2e-db
```

Set `INVENTORY_E2E_CAPTURE_DIR` to a writable directory to capture screenshots. The dashboard cases verify operational changes and refresh behavior through the same API, including purchase receipt updates. Hosted Supabase acceptance requires a configured project and an authorized account.

## Troubleshooting and production safeguards

- **Account configuration error** — Check the publishable key type and HTTPS project origin. Restart the frontend. A missing project will never grant access to the dashboard.
- **Invalid email link** — Confirm the exact origin, path and template. Opening several links or switching between localhost and 127.0.0.1 can lose the matching verifier. Request one fresh link from the intended browser.
- **API unavailable** — Check `docker compose ps`, the API URL and the exact frontend origin in CORS_ORIGINS. If using a different Next.js port, update the CORS and Supabase redirect settings together.
- **Inventory writes rejected** — Set `SITE_URL` to the exact origin shown in the browser. Ensure the frontend and backend use the same Supabase project and the API can reach its signing-key endpoint.
- **Inventory endpoint missing** — If `/openapi.json` lists only health and readiness, the running API image predates inventory. Rebuild the API with the command above. A healthy database alone does not check API route availability or identity setup.
- **Identity verification unavailable** — Confirm the root Compose environment sets `SUPABASE_URL`, recreate the API and verify its network can reach the project's public JWKS endpoint. Use a Supabase project configured with an ES256 or RS256 signing key.
- **Readiness failure** — Check the PostgreSQL health check and database connection string. An existing volume retains its original credentials. Changing the environment alone cannot reset its password. Preserve the volume and fix the configuration.
- **Port conflict** — Choose an unused host port or stop the conflicting local process after checking its owner. Keep the Compose internal database address at db on port 5432.
- **Before deployment** — Use managed secrets, dedicated least-privilege roles, TLS, restricted HTTPS origins, secure backups and `ENVIRONMENT=production`. Exclude credentials and query strings from upstream logs. Configure trusted email delivery and review cookie and caching policies. The supplied Compose setup is development-only.

See [product](docs/PRODUCT.md), [design](docs/DESIGN.md) and [architecture](docs/ARCHITECTURE.md) for scope and system boundaries.
