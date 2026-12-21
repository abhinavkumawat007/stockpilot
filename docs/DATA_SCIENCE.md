# M5 research foundation — Phase 6

## Acquisition and permitted use

The research source is the official [M5 Forecasting - Accuracy competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy), hosted by Kaggle with historical Walmart retail sales. The [Kaggle data listing](https://www.kaggle.com/c/m5-forecasting-accuracy/data?select=sales_train_validation.csv) identifies five CSV files and a published total size of 450.47 MB. The individual files are accessible after signing in and agreeing to the competition rules.

The [competition rules](https://www.kaggle.com/c/m5-forecasting-accuracy/rules) restrict data use to noncommercial purposes, including education and academic research. They also restrict sharing competition data with people who have not accepted those rules. Keep M5 research private within the permitted scope. Commercial deployment, external redistribution or use of M5-derived assets would require appropriate authorization. The research dataset remains separate from StockPilot's real customer inventory and purchasing records.

The completed development-only pipeline is documented in [Phase 6.6](#phase-66--end-to-end-development-pipeline-and-final-audit). The historical full-source acquisition and initial holdout construction commands below describe earlier work. Use the Phase 6.6 pipeline during model development to preserve the evaluation boundary.

### Download the official files

1. Sign in to your Kaggle account at the [official data page](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data). Read the rules and accept them if you agree.
2. Download the competition CSV files or the official `m5-forecasting-accuracy.zip` archive from that page. Keep any Kaggle token or credential file in your private Kaggle configuration, outside this repository.
3. From the repository root, create the intended raw source directory. Place the five extracted CSVs directly inside it. If downloading an archive, move the official ZIP into that directory and extract only the expected filenames without overwriting existing files.

```bash
mkdir -p data/raw/m5-forecasting-accuracy
raw_dir=data/raw/m5-forecasting-accuracy
unzip -l "$raw_dir/m5-forecasting-accuracy.zip"
unzip -n "$raw_dir/m5-forecasting-accuracy.zip" \
  calendar.csv sell_prices.csv sales_train_validation.csv \
  sales_train_evaluation.csv sample_submission.csv -d "$raw_dir"
```

If you already use the authenticated [official Kaggle CLI](https://github.com/Kaggle/kaggle-cli), the competition download command is `kaggle competitions download -c m5-forecasting-accuracy -p data/raw/m5-forecasting-accuracy`. Accept the rules through Kaggle first. The browser download avoids needing the CLI in this research environment. Preserve the original CSV contents and record the date you acquired them. Use a separate versioned directory for a subsequent source release.

## Actual inspection — December 18, 2026

The account holder confirmed acquisition of the official dataset on December 18, 2026. All five CSVs were present in `data/raw/m5-forecasting-accuracy/`. The actual [local inspection report](../data/reports/m5-inspection.json) was regenerated at 11:07:48 UTC using the pinned ML environment. File counts, shapes, fingerprints and the published sales-day ranges were verified.

| File | Size (bytes) | Rows | Columns | Parsed column types |
| --- | ---: | ---: | ---: | --- |
| `calendar.csv` | 103,469 | 1,969 | 14 | 7 string, 7 int64 |
| `sales_train_validation.csv` | 120,007,726 | 30,490 | 1,919 | 6 string, 1,913 int64 |
| `sales_train_evaluation.csv` | 121,736,518 | 30,490 | 1,947 | 6 string, 1,941 int64 |
| `sample_submission.csv` | 5,228,786 | 60,980 | 29 | 1 string, 28 int64 |
| `sell_prices.csv` | 203,395,785 | 6,841,121 | 4 | 2 string, 1 int64, 1 float64 |

The CSVs total 450,472,284 bytes (429.60 MiB). The downloaded `m5-forecasting-accuracy.zip` was 48,009,163 bytes, with SHA-256 `0349ba38a2efd30d0f5acc6394c1110e140e1a990c650d7b5ca44c5b25dd12f5`. All five archive members were read to completion to verify CRC integrity. Their decompressed byte lengths and SHA-256 values exactly matched the raw CSVs and the inspection report. These checks establish integrity of the local copy of the account holder's archive. The file-level SHA-256 fingerprints are recorded in the local JSON report.

### Sales and historical coverage

Both sales files contain the same 30,490 unique product/store series, covering 3,049 products, 7 departments, 3 categories, 10 stores and 3 states. All identifier fields are present, with zero duplicate IDs, duplicate pairs or ID/pair mismatches.

| Measure | Validation | Evaluation |
| --- | ---: | ---: |
| Observed day columns | 1,913 | 1,941 |
| First date | 2011-01-29 | 2011-01-29 |
| Last date | 2016-04-24 | 2016-05-22 |
| Recorded daily unit-sales cells | 58,327,370 | 59,181,090 |
| Recorded zeros | 39,777,094 (68.20%) | 40,241,819 (68.00%) |
| Missing cells | 0 | 0 |
| Negative, non-finite, fractional or other invalid sales values | 0 | 0 |

All sales day columns match consecutive calendar day keys. The evaluation file adds 28 days to the validation file and shares all 30,490 series and the first 1,913 day columns. The supplemental acceptance check read aligned sales chunks from both files and compared all 58,327,370 overlapping observed values. Every shared value and corresponding product/store hierarchy matched. Preserve the overlapping files separately for chronological research. Recorded zeros are observed unit-sales values; availability and unconstrained demand cannot be inferred from zero sales alone.

### Calendar, price and submission quality

- Calendar coverage runs from January 29, 2011 through June 19, 2016, across 1,969 unique dates and 282 weeks. There are zero duplicate dates or day keys, invalid dates, or invalid calendar numeric fields. All 7,542 missing cells are in the event name/type columns. The first event pair has 1,807 blanks per column and the second has 1,964 blanks per column. Name/type missingness matches within both event slots, and every day key maps to its consecutive chronological date.
- All 6,841,121 price records have complete key fields. No duplicate product/store/week keys, missing prices, negative prices, zero prices or invalid numeric values were detected. Every price week exists in the calendar, and all price product/store pairs match both historical sales files.
- Submission contains 60,980 unique, complete IDs matching the union of historical sales IDs exactly. Every one of its 1,707,440 forecast placeholders is zero. These cells are competition submission-template values.

Historical price coverage is measured across all product/store/week combinations in each sales file. A missing key is a coverage observation, and no price values were imputed.

| Price-key coverage | Validation | Evaluation |
| --- | ---: | ---: |
| Historical calendar weeks | 274 | 278 |
| Historical series/week keys | 8,354,260 | 8,476,220 |
| Keys with a price record | 6,597,201 | 6,719,161 |
| Keys without a price record | 1,757,059 (21.03%) | 1,757,059 (20.73%) |

Every sales series has at least one weekly price record. A supplemental bounded evaluation-sales scan identified 12,299,413 historical daily observations whose corresponding product/store/week has no price record. All of those observations have zero recorded sales, with zero positive sales observations lacking a price record. Weeks after the observed sales cutoff remain in the independent price and calendar files. Future feature construction must preserve the distinction between absent price records, observed sales and availability evidence.

## Isolated environment

Run the following from the repository root. The tested environment is Python 3.14.2 on macOS arm64, using the locally installed `python3`. The ML environment is independent of the Python 3.12 FastAPI environment. The requirements pin NumPy 2.3.5, pandas 2.3.3 and pytest 9.0.2, plus their resolved runtime and test dependencies.

```bash
python3 -m venv ml/.venv
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m pip check
ml/.venv/bin/python -m pytest ml/tests -q
```

`pip check` reported no broken requirements. No training framework, notebook server or Kaggle library is needed for this subphase.

## Reproduce the inspection

Run the following command from the repository root to reproduce the inspection of the December 18, 2026 acquisition. For a later acquisition, provide its actual date. An omitted acquisition date is recorded as unknown.

```bash
ml/.venv/bin/python -m ml.m5.inspect \
  --data-dir data/raw/m5-forecasting-accuracy \
  --acquired-on 2026-12-18 \
  --output data/reports/m5-inspection.json
```

The minimum inputs are the calendar, prices and at least one of the sales files. All present canonical files are inspected, with absent optional files listed explicitly. The command validates required column names, unique headers and consecutive daily columns beginning at `d_1`. Evaluation and validation sales files are inspected independently because their day ranges overlap. The report compares their observed axes and product/store identifiers, and records whether each header matches the published day range. The separate acceptance check described above additionally compared the overlapping sales observations.

The output JSON contains source and acquisition information, UTC inspection time, Python and library versions, exact local byte lengths and streamed SHA-256 digests. All processing settings are recorded. Checksums identify the bytes inspected and allow future repeatability checks. They are locally computed fingerprints, and provenance still depends on acquiring the archive through the official channel. The inspector checks file size and modification time across the inspection and refuses a changed source. It writes reports atomically outside the raw storage directory. Failed inspections do not replace an existing successful report.

### What the inspection records

| Area | Observations recorded |
| --- | --- |
| Each available file | Exact size, SHA-256, row and column counts, observed pandas dtypes by column, missing cell counts and largest parsed chunk size. |
| Sales | Day axes, date coverage through calendar keys, distinct identifiers for item, department, category, store and state, duplicate IDs and product/store series, inconsistent ID suffix/pair, observed zero cells, missing cells and value quality. |
| Calendar | Valid date range, day/date duplicate counts, invalid day/date tokens, distinct weeks and calendar numeric field quality. Ambiguous duplicate day keys are excluded from the day mapping. |
| Prices | Distinct product/store pairs and week keys, duplicate product/store/week keys, invalid or missing key fields, observed price quality, weeks absent from calendar and mapped date range. |
| Submission | ID counts, duplicate/missing/invalid IDs, the 28 forecast columns, placeholder numeric quality and overlaps with IDs in the available sales files. |
| Relationships | Sales days without a unique valid calendar mapping, mapped day/date/week coverage, distinct sales pairs with no price key, price pairs absent from a sales file, and historical series/week keys with and without a price record. |

Blank CSV cells are treated as missing. Identifier text is preserved, with missing, blank or surrounding-whitespace identifiers reported as invalid for key matching. Parsed dtypes may differ across chunks and all observed dtypes are reported. Sales quantities are checked as finite, nonnegative, whole numeric values within the exact-integer range of the inspection's float64 numeric representation. Calendar fields use their corresponding integer ranges; prices and submission values are checked for finite nonnegative values. Counts of invalid values are a union of the relevant checks, and individual diagnostic counts can overlap. Duplicate counts count occurrences beyond the first valid key, including duplicates spanning chunks. A price record's key coverage is measured independently of its price-value validity and duplicate status. Neither a blank sales cell nor a missing weekly price is imputed. Submission zero placeholders are reported independently from observed sales zeros.

## Deterministic subset access

The default subset source is validation sales when available, with evaluation sales available through `--sales-file sales_train_evaluation.csv`. The default selection takes the lexicographically first observed valid store and the first 20 distinct observed item IDs in that store. The actual M5 selection is store `CA_1` and 20 food items in the `FOODS_1` department. The exact identifiers are in the local report.

```bash
ml/.venv/bin/python -m ml.m5.inspect \
  --data-dir data/raw/m5-forecasting-accuracy \
  --max-stores 2 --max-items-per-store 50 \
  --sales-chunk-rows 128 --narrow-chunk-rows 25000 \
  --output data/reports/m5-two-store-inspection.json
```

Choose explicit observed identifiers using repeatable `--store` and `--item` flags. Explicit lists replace the relevant default count limit. The inspector rejects unknown requested stores, items absent from the selected stores and selected stores that have none of the requested items. With partial product coverage across stores, it selects available requested pairs. Sorting the observed identifiers makes the selection deterministic across CSV row order and chunk size. The exact selected store/item pairs and matching source-row count are in the report.

For downstream code, `ml.m5.dataset.iter_sales_subset` yields the selected wide sales rows in bounded chunks, retaining all existing chronological day columns. It does not randomly sample dates. A consumer can use the recorded pairs rather than reselecting after a data update. The default lexicographic subset is a reproducible engineering subset and may overrepresent early identifiers, categories or stores. It requires additional sampling design before drawing conclusions about the full retail population. Chronological training and evaluation windows will be specified separately in a later phase.

The actual-data inspection was repeated with sales chunks of 128 rows and narrow chunks of 25,000 rows. All substantive file statistics, SHA-256 fingerprints, relationship counts and the exact selected series matched the default run. Actual subset access through `iter_sales_subset` also yielded identical frames with sales chunks of 128 and 256 rows. The selected frame contains 20 rows, 1,919 columns and 38,260 recorded daily sales values, covering January 29, 2011 through April 24, 2016. Its parsed size is 0.30 MiB.

## Memory considerations

Wide sales files are scanned in 256-row chunks by default, and the price, calendar and submission files in 50,000-row chunks. An array with 256 rows and 1,941 numeric day columns occupies roughly 3.8 MiB at eight bytes per value. Parser overhead, string columns, missing-value masks and numeric quality operations require additional memory. The full wide sales matrix and a fully reshaped daily table are avoided. Distinct identifiers and product/store counts are kept in sets and counters. Price keys are represented by a bitset for each store/item pair, with one bit for each distinct observed week code, avoiding one retained Python tuple per price row. Memory for this index depends on the number of series and distinct week codes. File hashes are computed using one MiB blocks.

A separate explicitly synthetic fixture with 256 series, 1,941 evaluation day columns and 72,192 weekly price rows was inspected using the default settings. This run measured 118.77 MiB process peak RSS on macOS and largest parsed chunks of 3.89 MiB for evaluation sales and 6.77 MiB for prices. The inspection took 0.22 seconds locally. These are small-fixture measurements and do not estimate the actual competition dataset's peak memory or elapsed time. Reduce either chunk size if necessary on a constrained machine. A report records the largest parsed chunk per file, which excludes other temporary arrays, identifier indexes and process overhead.

### Actual full-dataset memory measurements

Each actual run used a separate Python 3.14.2 process on macOS arm64. Peak resident memory includes the interpreter, parser, NumPy temporaries, indexes and accumulated report data. It was measured using `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` (bytes on macOS). Wall time was measured using `time.perf_counter()`.

| Sales / narrow chunk rows | All-file inspection time | Peak process RSS | Largest parsed chunk overall |
| --- | ---: | ---: | ---: |
| 256 / 50,000 (default, including report write) | 21.505 s | 400.91 MiB | 14.39 MiB |
| 128 / 25,000 (comparison run, in-memory report) | 30.98 s | 260.12 MiB | 7.20 MiB |

In the default run, the largest parsed validation and evaluation sales chunks were 3.83 MiB and 3.88 MiB, respectively. The largest price chunk was 6.34 MiB, calendar chunk 0.85 MiB and submission chunk 14.39 MiB. Smaller chunks reduced peak memory by about 35%, with identical substantive inspection results. These are local measurements from the complete downloaded dataset.

## Storage and handoff

| Path | Contents |
| --- | --- |
| `data/raw/m5-forecasting-accuracy/` | Acquired official source files, treated as immutable and excluded from Git. |
| `data/processed/` | Future versioned derived datasets, excluded from Git. |
| `data/reports/` | Local inspection, provenance and future derived reports, excluded from Git. |
| `ml/m5/` | Reusable discovery, schema validation, inspection and subset access code. |
| `ml/tests/` | Explicitly synthetic test fixtures generated in temporary directories. |
| `ml/notebooks/` | Research notebook source when needed. Clear data-bearing cell outputs before tracking a notebook, and keep generated outputs under the ignored reports directory. |
| `ml/artifacts/` | Future model artifacts, excluded from Git. |
| `ml/.venv/` | Isolated Python environment, excluded from Git. |

The existing `ml/preprocessing`, `ml/features`, `ml/training`, `ml/evaluation` and `ml/inference` directories retain their placeholders. The ignore rules were checked for raw CSVs, processed files, JSON reports, virtual environments, notebook checkpoints, model artifacts, Kaggle credential files and M5 ZIP archives. Later phases will map external product and store identifiers explicitly and preserve source, version and time-boundary information as described in the [architecture handoff](ARCHITECTURE.md#data-science-handoff).

M5 records are fulfilled retail sales observations. Availability may constrain those sales, and unconstrained demand requires additional evidence. M5 cannot establish StockPilot's current on-hand inventory, stock movements, supplier performance or order history. Access to research files is local and independent of the operational API. No inventory records, feature transformations, model training or forecasts are part of this subphase.

## Verification

All 14 focused pytest cases passed using generated synthetic inputs, and passed again during actual-data acceptance. The checks exercise file discovery and optional files, duplicate/missing/misordered columns, empty and malformed CSVs, deterministic subset selection, unchanged chronological coverage, duplicate keys spanning chunks, missing and invalid source values, sales/calendar/price coverage, checksums, provenance and raw-directory output safeguards. The five actual source files passed archive integrity, schema, observed-value quality, historical coverage, relationship and reproducibility checks. Calendar event blanks and absent weekly price records are documented coverage characteristics. Git ignore checks confirmed that all five actual CSVs, the generated report and future processed data/artifacts are excluded. Phase 6.1 acceptance is complete.

## Phase 6.2 — Cleaning, normalization and validation

The preprocessing command reads the verified Phase 6.1 report and verifies source file lengths and SHA-256 fingerprints before processing. All five supplied source files are fingerprinted again before publication. The validation sales file determines the selected product/store series using the existing deterministic selection function. Evaluation series must match the validation identities and hierarchy, with the overlapping selected sales observations checked for exact equality. The source submission template is fingerprinted and remains unused in preprocessing.

### Normalization and cardinality rules

- Required identifiers retain their original source spelling. Empty, whitespace-bearing, nonprintable and inconsistent identifiers are rejected. Each source row must have a unique product/store pair and a matching source ID. Item, department, category, store and state hierarchy relationships must remain consistent across the sales files. `series_id` is the stable item/store composite shared across both files, and `source_id` retains the original validation or evaluation suffix. `day_id` retains the source daily column identifier.
- Selected sales quantities are read as original CSV tokens to validate nonnegative whole integers exactly. The supported upper bound is 2^53 − 1, consistent with the Phase 6.1 inspection contract. Invalid, fractional, negative and missing sales fail preprocessing. No selected sales cell is removed or adjusted, including large observed quantities.
- Calendar day keys and dates must be unique and consecutive, with consistent month, year, weekday, day-of-week, week code and binary SNAP flags. Each observed day must map to exactly one calendar record. Both blank fields in a calendar event slot indicate an absent event. A complete pair indicates a present event. A partial pair is explicitly classified as unknown, retaining the available text and nullable missing field. Missing calendar rows fail the join.
- Weekly prices must have unique product/store/week keys. Finite nonnegative decimal prices fit `decimal128(18,4)` exactly; excess precision fails rather than being rounded. A complete source scan confirmed at most three integer digits and two fractional digits in all 6,841,121 actual price records. Missing weekly keys and explicit missing price values remain null. `price_record_present` distinguishes an absent price row from a recorded row without a price value. No price interpolation or forward filling takes place.
- A temporary disk-backed SQLite index contains only selected product/store/week records relevant to the two observed sales periods. The unique key and calendar lookup implement many-to-one joins. Each selected daily sales cell yields exactly one output row. Wide source rows and small batches of selected long rows are streamed, and Parquet row groups are read back to verify unique series/date coverage, exact source quantities and the joined identifiers, calendar and price fields.

### Temporal and storage boundaries

The development artifact uses only `sales_train_validation.csv` through `d_1913`. The evaluation artifact includes only the additional observations `d_1914` through `d_1941`. The validation history is never appended again from the evaluation file. Develop future features and fitting inputs using the explicit development artifact path. Later observations are held in a separate directory, with their role recorded in the manifest. Calendar and weekly price lookups address the dates of each respective observation. Calendar and price records beyond `d_1941` are excluded from these joins. The current step establishes the source-data boundary; later model-specific chronological splits remain deferred.

The processed run contains the following files under the Git-ignored `data/processed/m5-prepared/` directory.

```text
development/sales.parquet
holdout/sales.parquet
manifest.json
```

Schema version 1 contains 26 columns. All identifier and indicator fields are required except event text and selling price, which are nullable as described above.

| Fields | Parquet logical type |
| --- | --- |
| `series_id`, `source_id`, `item_id`, `store_id`, `category_id`, `department_id`, `state_id`, `day_id`, `weekday` | String |
| `date` | Date32 (calendar day) |
| `units_sold` | Int64 |
| `wm_yr_wk` | Int32 |
| `wday`, `month` | Int8 |
| `year` | Int16 |
| `event_name_1`, `event_type_1`, `event_name_2`, `event_type_2` | Nullable string |
| `event_status_1`, `event_status_2` | String (`present`, `absent`, `unknown`) |
| `snap_CA`, `snap_TX`, `snap_WI`, `price_record_present` | Boolean |
| `sell_price` | Nullable decimal128(18,4) |

The manifest records the input inspection fingerprint, source provenance, exact file fingerprints and counts, selected source identifiers, chunk and storage parameters, schema and separate artifact roles. Each artifact records scanned and selected input records, excluded overlap, expected and actual output counts, chronological coverage, sales totals, observed zeros, missing values, event states, size and SHA-256. The temporary staging directory is removed on failure. Existing output with identical manifest and artifact fingerprints is retained on repetition; conflicts are rejected. The processing configuration and identical inputs reproduce the same output bytes.

### Run and verify

The only new dependency is `pyarrow==23.0.1` in the isolated pinned ML environment. Its Python 3.14 macOS arm64 wheel and Zstandard codec were verified. Typed Parquet supports exact nullable decimal prices, date fields and incremental row-group writes. [PyArrow ParquetWriter documentation](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetWriter.html)

The following historical command constructed the original development and holdout partitions before the final holdout was sealed. Current research uses the development-only Phase 6.6 pipeline for any new cohort.

```bash
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m ml.m5.preprocess \
  --data-dir data/raw/m5-forecasting-accuracy \
  --inspection-report data/reports/m5-inspection.json \
  --output-dir data/processed/m5-prepared
ml/.venv/bin/python -m pytest ml/tests -q
```

Repeat the preprocessing command to verify the same manifest and artifact checksums. Each execution validates the source files and reads back its generated partitions before publishing or accepting an identical result. To select a larger subset, use `--max-stores`, `--max-items-per-store` or repeated explicit `--store` and `--item` flags. The `--batch-series` parameter defaults to eight, controlling long-row batch size independently of the selected population. Use a separate output directory for different parameters.

```bash
ml/.venv/bin/python -m ml.m5.preprocess \
  --max-stores 2 --max-items-per-store 50 --batch-series 8 \
  --output-dir data/processed/m5-prepared-100
```

### Actual preprocessing results

The default selection exactly matches the Phase 6.1 report's 20 product/store series in `CA_1`. All 20 series were present in both files. An independent acceptance scan used the existing subset reader, reshaped only the selected source rows and performed pandas many-to-one joins against the raw calendar and filtered weekly prices. Every stored field and unit-sales value matched the independent result, with unique series/date keys. There were no positive sales observations lacking a price record in either partition.

| Measure | Development | Holdout |
| --- | ---: | ---: |
| Source day range used | `d_1`–`d_1913` | `d_1914`–`d_1941` |
| Dates | 2011-01-29 – 2016-04-24 | 2016-04-25 – 2016-05-22 |
| Selected series | 20 | 20 |
| Expected and verified daily rows | 38,260 | 560 |
| Exact total units sold | 76,789 | 1,077 |
| Recorded zero-sales rows | 21,085 | 250 |
| Missing sales or invalid quantities | 0 | 0 |
| Rows with absent weekly price key | 3,738 | 0 |
| Rows with present price key but missing recorded price | 0 | 0 |
| First event slot absent / unknown | 35,180 / 0 | 480 / 0 |
| Second event slot absent / unknown | 38,180 / 0 | 560 / 0 |
| Parquet artifact bytes | 176,148 | 18,746 |

The evaluation source's selected 38,820 cells include 38,260 validated overlapping cells. Those overlapping values were excluded from holdout output, leaving 560 later source observations. All 3,738 missing development prices remained null, with zero recorded sales on those observations. The local [preprocessing manifest](../data/processed/m5-prepared/manifest.json) records the exact source and output fingerprints and complete column-level missing counts.

### Performance and reproducibility

The initial actual default run took 9.957 seconds with a process peak RSS of 159.98 MiB on macOS arm64. It scanned 6,841,121 price records and indexed 5,026 selected relevant keys. The published Parquet data files total 194,894 bytes, plus a 9,865-byte manifest. Exporting the same default tables as uncompressed CSV would use 6,604,852 bytes, a measured 97.05% reduction with Parquet when considering data files alone. Parquet also retains the typed schema and nulls in the files.

Repeated processing of identical inputs reproduced byte-identical Parquet and manifest SHA-256 checksums. The actual two-store, 100-series test used the same eight-series batches and produced 191,300 development records and 2,800 holdout records, with 13 row groups in each partition. It completed in 7.928 seconds with measured peak RSS of 133.22 MiB. Its temporary outputs were removed after validation. These local timings vary with file-system caching and process startup, and full-population preprocessing performance remains unmeasured.

PyArrow reported macOS sandbox restrictions on hardware cache-size and NEON information queries. Codec support, file writes, schema checks, read-back validation and the independent join checks succeeded. No warnings were suppressed.

### Phase 6.2 verification and boundaries

All 35 focused ML tests passed, including the 14 Phase 6.1 tests and 21 additional preprocessing tests. They exercise exact typed normalization, malformed and missing sales, price gaps, calendar event states, duplicate keys, incorrect calendar fields, decimal precision, temporal separation, inconsistent overlap, artifact integrity, raw output safeguards and deterministic repetition. Dependency consistency and Git diff checks passed. Actual raw file checksums remain equal to Phase 6.1; the prepared Parquet files and manifest are ignored by Git.

The retained default research subset is deliberately small and concentrated in one store and department. Use an appropriate future sampling plan before drawing broader conclusions. These are fulfilled unit-sales observations, with zero sales and missing price records retaining their separate meanings. Availability, unconstrained demand and production inventory cannot be established from these fields alone. Feature construction, chronological model-fitting splits, full EDA and model training remain deferred. Phase 6.2 does not change operational application functionality or write business data.

## Phase 6.3 — Exploratory data analysis

### Development-only scope and reproducibility

The EDA command (`ml.m5.eda`) consumes the existing Phase 6.2 preprocessing manifest and its explicit `development/sales.parquet` artifact. It verifies the development role, validation source, day cutoff (at most `d_1913`), schema, SHA-256, identities, chronological coverage and manifest totals before analysis. The analysis reads no raw CSV or holdout sales bytes. It loads only the selected processed development history. Its output is a staged report directory that is published after the source fingerprints are rechecked. Repeated identical results are accepted without replacing existing files; differing analysis results need a new `--output-dir`.

The default subset comprises 20 distinct products in department `FOODS_1`, category `FOODS`, store `CA_1` (California), covering 1,913 days from **2011-01-29 to 2016-04-24**. It has 38,260 series-day records with no missing sales and no duplicate series/date keys. No additional subset was analyzed. This provides temporal depth but limited cross-store and product-category diversity. All results below describe this subset; they cannot be generalized to the full M5 population without broader sampling. Future subset choices should use store and category coverage and deterministic identifiers independent of future sales outcomes.

The calculations live in `ml/m5/eda_stats.py`; the headless Matplotlib charts live in `ml/m5/eda_charts.py`. The [educational notebook](../ml/notebooks/m5-eda.ipynb) uses the command's shared functions and report files. Matplotlib 3.10.8 and its six newly required pinned runtime dependencies are included in `ml/requirements.txt`. Optional Notebook 7.5.2, IPykernel 7.1.0 and their resolved dependencies are pinned in `ml/requirements-notebook.txt` for the verified macOS arm64 Python 3.14.2 environment. Seaborn and model-training frameworks were unnecessary. [Matplotlib package](https://pypi.org/project/matplotlib/3.10.8/) · [Jupyter Notebook package](https://pypi.org/project/notebook/7.5.2/)

From the repository root:

```bash
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m ml.m5.eda \
  --prepared-dir data/processed/m5-prepared \
  --output-dir data/reports/m5-eda
ml/.venv/bin/python -m pytest ml/tests -q
ml/.venv/bin/python -m pip check
```

Repeat the EDA command to compare all report checksums. Keep the tracked notebook output-free. Open a working copy in the ignored reports directory if you want to run and save cells interactively.

```bash
ml/.venv/bin/python -m pip install -r ml/requirements-notebook.txt
cp ml/notebooks/m5-eda.ipynb data/reports/m5-eda-notebook.ipynb
ml/.venv/bin/jupyter notebook data/reports/m5-eda-notebook.ipynb --ip=127.0.0.1
```

Run all notebook cells using the environment's Python 3 kernel. The notebook also works with the CLI reports already present. All generated charts, CSVs, JSON and saved notebook results in `data/reports/` are ignored by Git. The source `.ipynb` includes only explanatory text and executable cells, with empty outputs and null execution counts.

### Descriptive sales statistics

Totals are sums of recorded unit sales. Series-day statistics are across the 38,260 observations; aggregate daily statistics sum the 20 series on each complete date. Quantiles use linear interpolation and standard deviation uses the sample denominator. A zero is an observed quantity and participates in all applicable summaries.

| Measure | Series-day units | Aggregate daily units |
| --- | ---: | ---: |
| Observations | 38,260 | 1,913 |
| Total units | 76,789 | 76,789 |
| Mean | 2.007 | 40.141 |
| Sample standard deviation | 4.233 | 17.486 |
| Minimum | 0 | 0 |
| 5th percentile | 0 | 15 |
| 25th percentile | 0 | 28 |
| Median | 0 | 38 |
| 75th percentile | 2 | 51 |
| 95th percentile | 11 | 72 |
| 99th percentile | 21 | 88 |
| Maximum | 71 | 141 |

There are 21,085 zero-sales observations (55.11%) and 3,738 missing prices (9.77%). The highest-selling series contributes 24.18% of all units, the top five 71.12% and the top ten 86.82%. The median series-level daily sales standard deviation is 1.37 units, ranging from 0.56 to 8.87 units. The `series_statistics.csv` table contains each product/store distribution, total, sales share, variability and price coverage; the plotted boxplots include zero observations.

### Temporal structure and unusual observations

Daily plots include trailing 7- and 28-day descriptive means, requiring complete windows. Weekly aggregation uses Saturday–Friday M5 calendar weeks. Monthly aggregation uses calendar months, including leap-year days. The dataset contains 273 complete weeks and a final two-day partial week, plus 62 complete months and two partial months (three days of January 2011 and 24 days of April 2016). Period tables include dates present, expected days, complete days, partial-period flags and recorded unit totals. Partial totals have separate open markers and are excluded from complete-month seasonality comparisons. The month-of-year mean is day-weighted across complete months, avoiding distortions from unequal month lengths.

| Weekday | Complete days | Mean aggregate units/day |
| --- | ---: | ---: |
| Monday | 273 | 36.07 |
| Tuesday | 273 | 33.86 |
| Wednesday | 273 | 34.57 |
| Thursday | 273 | 35.94 |
| Friday | 273 | 43.54 |
| Saturday | 274 | 52.39 |
| Sunday | 274 | 44.54 |

Saturday has the highest mean and Tuesday the lowest. Among complete months, July has the highest mean daily units (45.75, 5 months and 155 days) and November the lowest (31.53, 5 months and 150 days). Longer-term changes in series activity and price coverage may affect these comparisons. The identifier-selected individual histories are `FOODS_1_001_CA_1`, `FOODS_1_002_CA_1` and `FOODS_1_003_CA_1`.

The descriptive spike rule flags quantities strictly above Q3 + 1.5 × IQR of each series' positive observations when at least four positives exist. It identifies 853 observations across the 20 series. The largest observation is 71 units for `FOODS_1_004_CA_1` on 2012-12-23. Every sales observation is retained. These are candidates for contextual review, and the full-history thresholds are descriptive statistics unavailable to an earlier-time model.

### Intermittent sales

The per-series tables report zero-sales percentage, nonzero-sales day count, longest consecutive zero run, average demand interval (ADI, observed days divided by nonzero-sales days), and sample standard deviation and squared coefficient of variation (CV²) of positive quantities. Missing observations or a date gap interrupt a known zero run. ADI is undefined for all-zero series; CV² requires at least two positive observations and a positive mean. No all-zero series appears in the actual subset, and both statistics are defined for all 20 series.

| Measure across series | Minimum | Median | Maximum |
| --- | ---: | ---: | ---: |
| Zero-sales percentage | 2.77% | 53.35% | 88.13% |
| Longest zero run (days) | 7 | 238.5 | 845 |
| ADI (observed days per positive day) | 1.03 | 2.14 | 8.43 |
| Positive-sales CV² | 0.271 | 0.502 | 1.004 |

Long zero runs may reflect different listing histories, availability, sales patterns or other factors absent from M5. Zero sales alone cannot establish stockouts or lost sales. The forecasts in future phases must remain forecasts of observed sales unless separate availability and demand evidence supports a different target definition.

### Price and calendar associations

The 34,522 priced series-days have 44 distinct recorded selling prices. All 3,738 missing-price rows have absent weekly price keys and recorded zero sales. Missing-price records are retained, and no price imputation is performed. Missingness ranges from 0% to 43.91% by series. The last month with missing prices is May 2013 (17 of 620 series-days); from June 2013 through the cutoff every selected series-day has a recorded price.

The following price bands use deduplicated empirical quartile boundaries over the priced observations. The first band includes both bounds; subsequent bands exclude the lower bound and include the upper bound. Prices retain source selling-price units; they do not identify inventory acquisition costs.

| Selling price band | Series-days | Mean units/series-day | Median units |
| --- | ---: | ---: | ---: |
| 0.97–1.78 | 8,865 | 5.320 | 3 |
| >1.78–2.38 | 8,410 | 1.633 | 0 |
| >2.38–3.28 | 10,396 | 0.783 | 0 |
| >3.28–9.48 | 6,851 | 1.132 | 0 |

The exact price-level table and the within-series price variation and correlations avoid relying solely on pooled price bands. Within-series Pearson and Spearman correlations require at least three paired sales/price days and variation in both quantities. Spearman correlations are defined for 18 series and range from −0.417 to +0.240 (median −0.073). The observed price-band differences can reflect item mix, time-varying assortment, calendar patterns and repeated weekly prices. These associations cannot establish price elasticity, promotion effects or causal relationships.

Event dates have at least one present calendar event slot. Non-event dates have both slots known absent; other dates are unknown. SNAP uses only the state-specific flag matching the series' state and compares complete state-aggregated days. The selected subset is exclusively Californian, so the other state flags do not enter the comparisons.

| Group | Complete dates | Series-days | Mean aggregate units/day |
| --- | ---: | ---: | ---: |
| Non-event | 1,759 | 35,180 | 40.37 |
| Event | 154 | 3,080 | 37.50 |
| CA SNAP inactive | 1,283 | 25,660 | 40.33 |
| CA SNAP active | 630 | 12,600 | 39.75 |

There were no unknown event or relevant SNAP states in this subset. Event type, weekday, season and product mix may confound these descriptive differences. SNAP flags indicate calendar policy timing, without identifying individual eligibility, purchasing behavior or causal impact.

### Generated reports and charts

The local [EDA report](../data/reports/m5-eda/summary.json) records the input and manifest fingerprints, subset identifiers, dependency versions, statistics and each generated artifact's checksum and byte length. It accompanies 14 CSV tables for reproducible numerical analysis and nine PNG figures, each labeled with subset size, store and date coverage.

| Chart | Purpose |
| --- | --- |
| [Daily sales](../data/reports/m5-eda/daily-sales.png) | Aggregate recorded units and 7-/28-day trailing means |
| [Weekly and monthly sales](../data/reports/m5-eda/period-sales.png) | Complete totals and explicit partial-period markers |
| [Seasonality](../data/reports/m5-eda/seasonality.png) | Weekday and complete-month means with sample counts |
| [Product distributions](../data/reports/m5-eda/product-distributions.png) | Total sales shares and daily boxplots |
| [Individual series](../data/reports/m5-eda/individual-series.png) | Identifier-selected histories and positive-sales spike flags |
| [Intermittency](../data/reports/m5-eda/intermittency.png) | Series zero shares, ADI versus positive-sales CV² and daily variability |
| [Price relationships](../data/reports/m5-eda/price-relationships.png) | Price-band distribution and within-series rank association |
| [Missing prices](../data/reports/m5-eda/missing-prices.png) | Monthly and product/store price coverage |
| [Calendar patterns](../data/reports/m5-eda/calendar-patterns.png) | Event and relevant state SNAP associations with sample counts |

### Performance, verification and future model selection

On the local macOS arm64 environment, the first measured CLI run took 13.06 seconds including Matplotlib's initial font-cache construction, with 248.36 MiB peak process RSS. A repeat with the font cache present took 1.43 seconds at 246.47 MiB peak RSS. This includes statistics, CSV and PNG creation, checksum generation and output checking; the pipeline never expands the full M5 history. The 176,148-byte development Parquet produces 1,384,017 output bytes across 24 report files (1,232,489 bytes of PNGs, 140,951 bytes of CSVs and 10,577 bytes of JSON). All 24 report checksums matched on repeat execution. These measurements depend on local caching, chart rendering and environment; larger EDA subsets were not benchmarked.

Before and after execution, the size, modification time, metadata change time and inode of all five raw CSVs, both processed Parquet files and the preprocessing manifest matched. The development Parquet and manifest SHA-256 also matched. Raw and holdout artifacts were checked using file metadata only, so their sales bytes were never opened during EDA. Git exclusions were verified for the actual raw and processed artifacts, generated reports, notebook outputs and virtual environment. PyArrow's existing macOS sandbox hardware-information warnings remain, without affecting report validation. All nine rendered figures were visually inspected. All seven code cells of the Jupyter notebook executed successfully using a local kernel; no executed notebook was written back to the source file.

All 47 ML tests passed, including 12 new synthetic EDA tests covering distributions, aggregation, complete periods and missing observations, intermittency and zero boundaries, missing prices and calendar flags, spike preservation, explicit development-only access, artifact validation and reproducibility. The targeted run with Python `FutureWarning` treated as an error also passed. Dependency consistency checks passed.

The observed weekly structure motivates comparing naive and seasonal-naive baselines in later chronological evaluation. Zero-heavy series motivate evaluating intermittent-sales approaches alongside general forecasting methods. MAPE is undefined when actual sales are zero; use appropriate MAE, RMSE and scaled error metrics with valid scaling denominators, and consider aggregate WAPE only when aggregated actual units are positive. Use series-level as well as aggregate evaluation to avoid hiding weaker performance in low-volume products. Fit preprocessing and model features using only the training history available at each chronological cutoff. EDA moving means, full-history thresholds, descriptive price bands and correlations are exploratory outputs only and must not become historical features calculated using future data. Broader identifier-based sampling, model-fitting splits, feature engineering, holdout evaluation and model training remain future work. No operational data or application functionality changed.

## Phase 6.4 — Leakage-safe time-series features

### Source boundary and implementation

`ml/m5/features.py` reuses the verified Phase 6.3 development loader, the Phase 6.2 typed schema and the existing artifact checksum and publication utilities. The default input is the original 20-product/store, 1,913-day development Parquet through `d_1913`. The loader validates its path, SHA-256, schema, validation source identifiers, date bounds and manifest totals before computing features. The evaluation partition and raw evaluation CSV are never opened, including during verification. The feature pipeline consumes only the prepared development observations.

Each product/store series is sorted by calendar date and processed separately. Series identity, unique dates, source day identifiers, weekday, month and year are checked. Dates remain timezone-free calendar days. Within a series, reindexing to a complete daily calendar makes missing dates explicit, with nullable quantities; the resulting features are aligned back to the original observations. All original rows, including warm-up rows, genuine zeros and the original target values, are retained. The existing development loader requires complete recorded targets. The pure feature builder can also represent missing target observations for future reuse and synthetic gap tests.

The loader holds the small selected development input in memory. The output is built and written one series at a time as Zstandard-compressed Parquet row groups, keeping the working feature table bounded by one series. A read-back pass validates the exact identifiers, original dates and targets in each row group, the schema, counts and missing-value totals. Staged artifacts are published only after development and preprocessing manifest hashes are rechecked. Identical repeated outputs are accepted without overwriting files; conflicting outputs fail and require a separate output directory. No additional dependency was required.

### Feature contracts and availability

The default artifact has ten source columns plus 38 generated features (48 total columns). Each column's manifest entry contains its name, Arrow logical type, nullability, availability classification, units, original source columns, lookback in calendar days, definition and missing-value rule. The source identifiers `series_id`, `source_id`, `item_id`, `store_id`, `category_id`, `department_id`, `state_id` and `day_id` remain strings, `date` remains Date32, and `units_sold` remains Int64. The target is nullable in the reusable output schema, though all 38,260 actual target values are present. `series_id` and `date` are observation keys. The source and day identifiers carry provenance; the target is a label. Product, category, department, store and state identifiers are static metadata. Later fitting code must explicitly select feature columns and handle metadata according to its role.

There are eight known-in-advance calendar features, 26 previously observed sales features and four previously observed price features. The calendar values use deterministic dates or the verified event and SNAP calendar. Event and SNAP schedules are available to future forecasting only when the relevant schedule was known at the forecast origin. Their recorded values do not establish customer purchase behavior or eligibility.

#### Calendar features (8)

| Feature | Definition | Parquet type |
| --- | --- | --- |
| `day_of_week` | ISO weekday, Monday 1 to Sunday 7 | Int8 |
| `day_of_month` | Calendar day 1–31 | Int8 |
| `month` | Calendar month 1–12 | Int8 |
| `week_of_year` | ISO week number 1–53 | Int8 |
| `is_weekend` | Saturday or Sunday | Boolean |
| `event_1`, `event_2` | True for a known present event, false for a known absent event | Nullable Boolean |
| `snap_active` | SNAP indicator for the product/store's own state (CA, TX or WI) | Nullable Boolean |

Unknown event status and an unknown state or SNAP flag remain null. ISO week numbering is derived from the date and may cross calendar-year boundaries. It is distinct from the M5 Saturday–Friday retail week used for the source selling price join.

#### Historical sales lags (4)

For prediction date `t`, `lag_k = units_sold[t − k calendar days]`, with default `k ∈ {1, 7, 14, 28}`. Lag values are nullable Int64 unit counts. A lag is null when the required date or its quantity is unavailable; an observed zero is retained as zero. The configurable lags and rolling windows accept distinct positive integer day counts up to 1,913, sorted deterministically.

#### Historical rolling features (18)

Each default window `w ∈ {7, 14, 28}` comprises exactly the calendar dates `t − w, ..., t − 1`, all strictly before `t`. The implementation shifts sales by one day before applying the rolling calculation. Every date in the window must have a recorded quantity; missing dates and unknown quantities invalidate the entire window. The following six features are produced for each window:

| Feature name (`w` is the window length) | Formula | Parquet type |
| --- | --- | --- |
| `rolling_mean_w` | Sum of window quantities divided by `w` | Nullable Float64 |
| `rolling_std_w` | Sample standard deviation, denominator `w − 1` | Nullable Float64 |
| `rolling_min_w` | Minimum quantity in the window | Nullable Int64 |
| `rolling_max_w` | Maximum quantity in the window | Nullable Int64 |
| `rolling_zero_ratio_w` | Count of recorded zero days divided by `w` | Nullable Float64 |
| `rolling_nonzero_days_w` | Count of days with positive recorded sales | Nullable Int32 |

A configured one-day window has undefined sample standard deviation. Ratios are fractions from 0 to 1. A complete zero-only window has zero mean, minimum, maximum and nonzero-day count, and its zero ratio is 1. Standard deviation is zero when at least two quantities are present and equal. All other incomplete-window values remain null, including minima and counts.

#### Expanding intermittent-sales features (4)

These summarize only the available observations before `t`, within the same product/store series.

| Feature | Formula | Parquet type / missing rule |
| --- | --- | --- |
| `historical_observed_days` | Count of all prior days with recorded sales | Int32; zero before any observation |
| `historical_zero_ratio` | Prior zero-sales count divided by prior observed-day count | Nullable Float64; null if no recorded prior days |
| `days_since_last_positive` | Calendar difference from the most recent prior **recorded** positive-sale date | Nullable Int32; null if a prior positive sale has never been observed |
| `historical_nonzero_mean` | Sum of prior positive quantities divided by prior positive-day count | Nullable Float64; null before any recorded positive sale |

Missing dates and unknown quantities contribute to neither count nor quantity summaries. Days since last positive measures elapsed calendar time from the last known positive observation, including gaps; it cannot establish the actual time of the most recent sale across unknown dates. Never-sold and all-zero histories retain null positive-sales statistics. Zero sales are observed sales quantities and cannot establish stockouts or unconstrained demand.

#### Historical price features (4)

The source selling price is the recorded weekly price aligned to each daily observation, represented by an exact nullable decimal. M5 does not establish when future realized selling prices are announced or available. The currently dated `sell_price` remains in the prepared artifact for retrospective research. The feature output uses historical prices as of dates before `t` and assumes they have been recorded and are available by the prediction origin.

| Feature | Formula / missing behavior | Parquet type |
| --- | --- | --- |
| `price_lag_1` | Recorded price on `t − 1`; unavailable date or price yields null | Nullable Decimal128(18,4) |
| `price_lag_1_missing` | True when the previous day's price is unavailable, including start of history | Boolean |
| `price_change_1d` | `price[t − 1] − price[t − 2]`; null unless both prices are available | Nullable Decimal128(18,4) |
| `price_relative_change_1d` | `price_change_1d / price[t − 2]`; null if either price is missing or denominator is zero | Nullable Float64 |

The relative price change is a fraction, and both prices and absolute changes retain source selling-price units. Repeated weekly prices can produce real zero daily changes. Missing prices are retained without forward-filling or interpolation. No information about current or future realized prices is included in these features. Forecasting with a known future price schedule would require explicit proof of its availability at the origin and a documented future feature contract. Selling prices are distinct from inventory acquisition costs.

### Run and verify

From the repository root, reuse the isolated environment and pinned dependencies.

```bash
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m ml.m5.features \
  --prepared-dir data/processed/m5-prepared \
  --output-dir data/processed/m5-features
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

The two output files are local, Git-excluded [features.parquet](../data/processed/m5-features/features.parquet) and [manifest.json](../data/processed/m5-features/manifest.json). `schema_version` 1 and `processing_version` `m5-causal-features-v1` identify the definition. The manifest captures the exact input development and preprocessing manifest hashes, subset identifiers, dependency versions, date coverage, feature configuration, source and feature schema, row totals, target quantities, missing counts and output checksum. Re-run the same command to verify deterministic publication. Different lag or window configurations require a new output directory, for example:

```bash
ml/.venv/bin/python -m ml.m5.features \
  --lags 1 7 14 --windows 7 14 \
  --output-dir data/processed/m5-features-short
```

### Actual M5 verification results

All 38,260 original series/date observations remain, with exactly 76,789 units sold and all 21,085 recorded zero-sales rows. There are 20 row groups, one for each product/store series, and 38,260 unique series/date keys. Date coverage remains 2011-01-29 through 2016-04-24. The default artifact contains 48 columns. Independent NumPy window calculations, prior-date lookups, calendar computations and explicit history accumulation verified all 1,453,880 generated feature cells across all 20 series, including exact integer, Boolean, decimal and null results. Floating-point statistics matched within numerical tolerance; the maximum absolute rolling standard deviation difference was approximately 1.36 × 10⁻¹² units. All source identifiers, dates and targets matched exactly. Additional real-data prefix generation and target/price perturbation checks passed for each of the 20 series.

| Default feature | First valid date across the complete histories | Null rows |
| --- | --- | ---: |
| `lag_1` | 2011-01-30 | 20 (0.052%) |
| `lag_7`, each 7-day rolling feature | 2011-02-05 | 140 (0.366%) each |
| `lag_14`, each 14-day rolling feature | 2011-02-12 | 280 (0.732%) each |
| `lag_28`, each 28-day rolling feature | 2011-02-26 | 560 (1.464%) each |
| `historical_observed_days` | 2011-01-29 | 0 |
| `historical_zero_ratio` | 2011-01-30 | 20 (0.052%) |
| `days_since_last_positive`, `historical_nonzero_mean` | Series-dependent | 3,797 (9.924%) each |
| `price_lag_1` | Series-dependent | 3,758 (9.822%) |
| `price_lag_1_missing` | 2011-01-29 | 0 |
| `price_change_1d`, `price_relative_change_1d` | Series-dependent | 3,778 (9.874%) each |

All calendar fields, static identifiers and targets are complete in the actual subset. The 3,758 unavailable previous-day prices comprise 20 initial observations and the 3,738 previously verified missing source prices; the non-null missing indicator marks them explicitly. Of 38,260 rows, 34,163 contain non-null values across all 48 columns. No rows are removed due to missing warm-up, price or intermittent-sales features. The manifest includes full column-level coverage.

### Correctness, performance and source integrity

All 65 ML tests passed, comprising the existing 47 tests and 18 new synthetic feature tests, with `FutureWarning` treated as an error. The tests check exact lags and rolling formulas, window boundaries, genuine zeros, gaps and unknown quantities, intermittent and all-zero histories, calendar alignment, state-specific SNAP, known/unknown event flags, historical prices and denominator handling, duplicate and mixed-series rejection, schema and row preservation, development-only file access and deterministic artifacts. The three explicit leakage regressions verify that changing the current target/price leaves same-date features unchanged, perturbing all future targets/prices leaves the earlier values identical, and prefix-only generation equals the corresponding full-history prefix exactly. All three checks also passed over the actual 20 series with no exceptions.

| Measure | First run | Repeat run |
| --- | ---: | ---: |
| End-to-end feature CLI time | 0.590 s | 0.546 s |
| Peak process RSS on macOS arm64 | 163.33 MiB | 163.81 MiB |
| Feature Parquet bytes | 1,628,904 | 1,628,904 |
| Manifest bytes | 24,111 | 24,111 |

The feature Parquet SHA-256 is `042e5d745cf6e969959c7bfefa0fed78facab6211769cac0eddf3d9ef756983f`. Both Parquet and manifest reproduced byte-identically across two fresh CLI processes. Timings include Python imports, generation, read-back, hash checks and publication. RSS includes Python, pandas and PyArrow; it is the observed peak on the default subset, and it is not a full-population benchmark. The temporary 100-series preprocessing output from Phase 6.2 no longer exists. A larger prepared subset can be supplied through the same `--prepared-dir` contract, but it was not recreated or benchmarked in this phase because that would exceed the specified development-only data boundary. Multi-series grouping and isolation are verified by synthetic fixtures and the real 20-series run.

Before and after both executions, the five raw CSVs, both original Parquet partitions and preprocessing manifest matched by inode, size, modification time and metadata change time. The four raw files without evaluation targets were additionally rehashed against the Phase 6.2 manifest and verified unchanged, along with the development Parquet and preprocessing manifest SHA-256. The raw evaluation CSV and processed holdout were checked by filesystem metadata only, preserving the explicit holdout-access restriction. Git exclusions cover all actual source and generated files. `pip check` and Git diff checks passed. Existing PyArrow macOS sandbox warnings for hardware cache-size and NEON queries remain; feature generation and Parquet verification succeeded.

### Future chronological evaluation and multi-step forecasting

The generated feature rows describe a one-day-ahead information boundary, assuming all historical observations through `t − 1` are available. For a later horizon with fixed forecast origin, the actual sales on intervening future dates are unavailable. Recursive predictions, direct horizon-specific features or another explicitly origin-aware strategy will be necessary. Rolling and expanding historical features must also be updated from data available at the origin or from appropriately identified model predictions under that chosen strategy. Observed price lags are usable only when their observation dates fall within the origin's known information; future prices and future event/SNAP calendars require explicit availability contracts.

The artifact retains warm-up and missing values for the subsequent chronological splitting phase to handle explicitly. It uses no global fitted statistics, scaling, imputation or target encoding. The next phase must preserve chronology and choose feature columns using their availability classifications, fitting transformations only to the appropriate training history. Model training and final evaluation remain deferred. The observations represent fulfilled sales, with stockouts, lost sales and unconstrained demand unobserved. This phase made no production application or inventory changes.

## Phase 6.5 — Temporal splitting and leakage-safe preprocessing

### Expanding-window validation

A chronological backtest reproduces the information boundary under which a forecast would have been issued. Random row splitting can place later observations of the same series in a training set and let temporal patterns or derived features inform earlier predictions. Each expanding fold here trains from the first development date through its inclusive forecast origin, then evaluates the next 28 calendar days from that single origin. Later folds extend their training histories with observations that have become available since the preceding origin. They have disjoint validation windows, and every product/store series uses exactly the same cutoffs.

`ml/m5/backtest.py` reuses the verified Phase 6.4 feature manifest and Phase 6.2 development loader. It checks the causal feature artifact identity, declared path, checksum, configuration, schema, counts and column missingness. It also verifies that every original source identifier, date and target matches the prepared development table exactly. The split logic requires complete common series/date coverage, unique contiguous series blocks, ascending identifier order and validation-source identifiers through at most `d_1913`. The evaluation partition remains separate and unread.

The actual 20-series subset covers 2011-01-29 through 2016-04-24. All three proposed folds were verified against this history.

| Fold | Training through | Forecast origin | Validation days | Validation dates (inclusive) | Training rows | Validation targets |
| --- | --- | --- | --- | --- | ---: | ---: |
| 1 | `d_1829` | 2016-01-31 | `d_1830`–`d_1857` | 2016-02-01 – 2016-02-28 | 36,580 | 560 |
| 2 | `d_1857` | 2016-02-28 | `d_1858`–`d_1885` | 2016-02-29 – 2016-03-27 | 37,140 | 560 |
| 3 | `d_1885` | 2016-03-27 | `d_1886`–`d_1913` | 2016-03-28 – 2016-04-24 | 37,700 | 560 |

Each training period starts on `d_1` (2011-01-29). The origin is defined as the end of the recorded origin day, when the history through that day is assumed available. The horizon starts the following date and includes steps 1–28. Each validation window contains 28 labels for every one of the 20 series, giving 1,680 unique validation series/date keys across 84 days. Training windows intentionally overlap, and earlier validation observations become eligible for training only once a later origin makes them historical. Fold 3 accounts for all 38,260 development rows between training and validation. The final 28-day evaluation holdout remains beyond the development boundary.

### Fixed forecast origin and availability policy

Phase 6.4 generated causal features for individual observation dates, suitable for one-step information availability. For example, `lag_1` at date `t` uses recorded sales on `t − 1`. When forecasting 28 dates from origin `o`, the realized sales at `o + 6` are unavailable when issuing the step-7 forecast. Using the precomputed `lag_1` at step 7 would leak the sixth validation target. Similar leakage can arise through rolling statistics, expanding intermittency summaries and realized price lags.

The new model-facing interface constructs 28-step inputs using only the selected historical rows and calendar dates generated directly from the origin and horizon. It does not consult the validation rows to construct its features. The contract records the following availability policies for every source and generated field.

| Information | Fixed-origin availability |
| --- | --- |
| Training targets and one-step historical sales features | History through the origin only; retain original quantities and earlier causal features |
| Validation targets | Separate scoring labels keyed by series, origin, target date and horizon step |
| Deterministic date fields | Generate weekday, day of month, month, ISO week and weekend directly from forecast dates |
| Calendar event and SNAP schedules | Historical values retained; future schedule requires evidence of publication or availability at the origin |
| Previously observed selling prices | Historical price lags, changes and missing indicators retained through origin; future realized price fields unavailable |
| Static product/store metadata | Fit the identity mapping on training rows only; use that mapping to populate future inputs |
| Source identifiers | Retain in original features for provenance; the model interface uses explicit series and date keys |

The preprocessor accepts an exact calendar-input schema and verifies every value against origin-derived dates. It rejects extra target, lag, rolling, intermittency, price or unverified schedule fields even when a caller tries to append them explicitly. Prediction output is checked again against its exact schema, series identity, origin and horizon dates. The conservative uniform prediction policy keeps every precomputed future historical-sales or price feature outside the 28-step prediction table, including features that a later model strategy might be able to construct safely for individual early steps. This prevents accidentally treating an ordinary one-step feature row as a fixed-origin model input.

M5's recorded calendar contains event and SNAP indicators but does not establish their origin-specific publication history. The default future input therefore contains deterministic date features only, while historical event and SNAP values remain available as context. Any future known-ahead covariate must enter through a separate origin-dated schedule with an explicit series/target-date key, immutable source and version, and verified availability date at or before the forecast origin. The manifest records this contract and an empty optional known-ahead covariate list. Realized prices do not qualify as known-ahead price plans. No schedule availability is inferred from retrospectively recorded values.

### Model input contract and training-only preprocessing

`prepare_forecast_inputs` returns a `ForecastInputs` instance for one fold, with the following independent pieces:

- `history_inputs` contains 45 columns, including series/date keys, static identifiers and Phase 6.4 historical features. Historical rows end at the forecast origin. The target and provenance-only fields are excluded from this table.
- `history_targets` contains the same ordered `series_id` and `date` keys plus the original exact Int64 `units_sold` labels. These are the observed sales available by the origin.
- `prediction_inputs` contains 14 typed columns: series identifier; original item, store, category, department and state identifiers from the training identity map; `forecast_origin` and target `date` (Date32); `horizon_step` (Int8); and the five deterministic calendar fields. Each series has exactly 28 ordered future dates. The object also carries the fold definition, fitted preprocessing contract and feature schema version 1.
- `prepare_validation_targets` is a separate function returning a scoring table of `series_id`, `forecast_origin`, `date`, `horizon_step` and Int64 `units_sold`. Its keys align exactly with `prediction_inputs`. This table is supplied only during later evaluation, after predictions have been generated.

The training selection is materialized from the exact fold row ranges, which also prevents historical table buffers from containing unselected later observations. Row ranges are stored as zero-based, start-inclusive and stop-exclusive positions in the verified feature Parquet's series/date order. No duplicated training, validation or forecast data tables are written to disk. The reusable API regenerates them as needed.

For this phase, the genuinely needed preprocessing is a fold-scoped identity and schema contract. `FoldPreprocessor.fit` accepts only training inputs with exact fold keys. It checks consistent static metadata for each series and records training-only missing-value counts. Its prediction transformation populates static fields exclusively from the fitted history and validates the origin-generated calendar. Numeric and categorical values use their original types; categorical identifiers remain unchanged strings. Null features and the historical missing-price indicator remain intact. No rows are dropped, no prices are filled, and no scaler, encoder or imputer is fitted. This makes the absence of learned transformations explicit in each fold's manifest. If a future model needs one, its fitting must occur independently inside that fold using eligible training data only. Missing target labels, where present in later datasets, remain null and must be handled explicitly during model fitting or scoring. Genuine zero targets remain zero. The actual development dataset has complete targets.

For future direct multi-horizon models, the history and origin-date/horizon keys provide an appropriate starting contract for constructing horizon-specific training examples. For future recursive models, predictions can update lag or rolling state without introducing intervening realized validation outcomes. Historical price lags in the history table retain their Phase 6.4 one-day availability semantics. They are not automatically advanced into the forecast period. Multi-step model architecture, horizon-specific feature construction and recursive state updates remain deferred to the modeling phase.

The programmatic interface can be used without materializing copied fold datasets:

```python
from ml.m5.backtest import (
    DEFAULT_PREPARED, DEFAULT_FEATURES, load_verified_features,
    generate_folds, prepare_forecast_inputs, prepare_validation_targets,
)

features, config, provenance = load_verified_features(DEFAULT_PREPARED, DEFAULT_FEATURES)
fold = generate_folds(features)[0]
forecast = prepare_forecast_inputs(features, fold, config)
# Future forecasting code receives forecast, which contains training history
# and safe forecast-date inputs. The following label table is for scoring only.
scoring_targets = prepare_validation_targets(features, fold)
```

### Evaluation contract

Future forecasts must be joined to separate evaluation labels using the full `(series_id, forecast_origin, date, horizon_step)` key. Evaluate by series, horizon and pooled observation counts, report missing-label coverage, and compare model results only over consistent evaluation rows. Let `y` be observed units sold and `ŷ` be forecast units. The manifest contains metric definitions and undefined-denominator policies, with no computed model scores.

| Metric | Definition | Units / boundary |
| --- | --- | --- |
| MAE | Mean of `abs(ŷ − y)` | Units sold |
| RMSE | Square root of mean squared error | Units sold |
| WAPE | `sum(abs(ŷ − y)) / sum(y)` | Fraction (multiply by 100 to express percent); null for zero total actual sales, report absolute error and counts |
| Forecast bias | Mean of `ŷ − y` | Units sold; positive indicates overforecast and negative underforecast |
| Optional MASE | Validation MAE divided by the training-only seasonal-naive mean absolute difference | Dimensionless; null if scale is unavailable or zero |

For optional MASE, the scale is calculated independently for each fold and series as the mean of `abs(y[t] − y[t−7])` over valid seven-calendar-day pairs in the training period, both observed by the forecast origin. Missing pairs are excluded; no valid pairs or a zero denominator makes the metric undefined. Any aggregate MASE must report the valid-series count. Zero-sales labels are valid MAE, RMSE and bias observations, and their contribution to WAPE is handled via the aggregate denominator. This avoids MAPE's per-observation division by zero. Metric evaluation, predictions and model performance measurement are deferred until there are real forecast outputs to score. The target is observed fulfilled sales, with stockout-censored unconstrained demand requiring separate evidence.

### Reproduction and generated artifacts

From the repository root using the existing isolated pinned ML environment:

```bash
ml/.venv/bin/python -m ml.m5.backtest \
  --prepared-dir data/processed/m5-prepared \
  --feature-dir data/processed/m5-features \
  --output-dir data/processed/m5-backtest
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

The Git-excluded output consists of [folds.json](../data/processed/m5-backtest/folds.json), containing the three fold definitions, row ranges and training-only preprocessing reports, and [manifest.json](../data/processed/m5-backtest/manifest.json), containing schema version 1, processing version `m5-fixed-origin-backtest-v1`, checksums of the original development and feature artifacts and both input manifests, feature schema and availability rules, the explicit forecast input/scoring schemas, evaluation definitions, horizon, configuration and output checksum. The original development and feature Parquet files remain the single source of data. The two JSON files are staged before publication and the inputs rehashed. Repeating the command accepts byte-identical output; incompatible existing output fails rather than being overwritten. No additional dependencies were added.

### Actual verification and resource usage

All three actual folds were validated against independent date filters of the prepared development frame. Every selected training and validation label matched the original series/date key and quantity. The three validation windows contain 276, 268 and 268 genuine zero targets respectively, with all 1,680 target rows present and distinct. All prediction keys, 28-step horizons, date-derived calendar fields and training-only identity mappings matched the required contract. The history table contains 45 columns, and the prediction table contains 14 columns. The actual source contains 20 series in every fold.

Adversarial tests also recomputed the actual Phase 6.4 features after replacing all post-origin sales, selling prices and event/SNAP observations within the development history. For each of the three origins and all 20 series, the altered realized validation lags and labels changed, while the entire model-facing historical input/target tables, training-only preprocessing contract and forecast-date input table were identical. This demonstrates fixed-origin isolation even when the precomputed validation `lag_1` at step 7 depends on modified realized step-6 sales. The changes were in memory only. The original source and feature files were retained unchanged.

The complete regression suite passed **92 ML tests**, including the 65 previous tests and 27 new temporal validation and preprocessing regressions, with `FutureWarning` treated as an error. They cover exact phases of the expanding folds, date and series alignment, range and horizon bounds, disjoint training/validation ranges, preservation of integer/zero/missing labels, guarded calendar and identity contracts, rejection of post-origin sales and unproven prices or schedules, training-only fitting, validation-label perturbation, deterministic output and development-only file access including checks against a holdout alias.

| Measurement on local macOS arm64 | First run | Repeat run |
| --- | ---: | ---: |
| End-to-end CLI time | 0.681 s | 0.657 s |
| Peak process RSS | 193.98 MiB | 196.75 MiB |
| Fold definitions file | 20,591 bytes | 20,591 bytes |
| Backtest manifest | 35,113 bytes | 35,113 bytes |

Both output files reproduced byte-identically across fresh processes, totaling 55,704 bytes with no duplicated Parquet data. The measured CLI includes Python startup/imports, verification, model-input contract checks, JSON generation, fingerprints and publication. Peak RSS includes the loaded development/feature tables and per-fold selected rows. The independent adversarial validation is a separate check and is excluded from these measurements. Full-population and larger-subset resource usage are unmeasured.

All five raw CSVs, both original prepared Parquet partitions, the prepared manifest, the feature Parquet and feature manifest matched by file size, inode, modification time and metadata change time before and after generation. The four raw files without holdout target values were rehashed against the existing preprocessing manifest; the development Parquet, prepared manifest, feature Parquet and feature manifest also had matching SHA-256 fingerprints. The raw evaluation CSV and processed holdout were verified using metadata only, preserving the restriction against reading evaluation sales. Git exclusions cover all source and generated artifacts. Dependency consistency, Git diff checks and the full ML regression suite succeeded. Existing PyArrow sandbox hardware-information warnings remain and did not affect the checks.

Phase 6.5 prepares reproducible chronological validation and origin-bound preprocessing for the selected 20-series research subset. Event/SNAP and possible future price schedules still require origin-dated evidence; multi-step strategy selection, actual forecast models and scoring remain later work. No production application, database or inventory data was changed.

## Phase 6.6 — End-to-end development pipeline and final audit

### Integrated lineage and execution

`ml/m5/pipeline.py` orchestrates the existing inspector, preprocessing, feature engineering and temporal backtest functions in dependency order. EDA remains an optional reporting stage. The research workflow now has an explicit development-only allowlist consisting of `sales_train_validation.csv`, `calendar.csv` and `sell_prices.csv`. Missing required files, symbolic aliases and aliases of the evaluation source are rejected before reading their contents. The source evaluation CSV and processed evaluation holdout stay sealed. The submission template is also excluded from pipeline inspection. The earlier full-source inspector and preprocessing interfaces remain available for the historical acquisition procedure; current modeling work should use this development-only pipeline.

```mermaid
flowchart TD
    R[Official validation sales, calendar and prices] --> I[Development inspection and source SHA-256]
    P[Existing Phase 6.1 reference report] --> I
    I --> C[Cohort selection from identifiers and metadata]
    C --> N[Verified development Parquet and manifest]
    N --> F[38 causal features and manifest]
    N --> E[Optional EDA report and charts]
    F --> B[Three expanding-window fold definitions]
    B --> V[Origin-safe history, prediction and scoring contracts]
    V --> M[Atomic pipeline bundle and lineage manifest]
    E --> M
    H[Sealed evaluation sales and holdout]:::sealed
    classDef sealed stroke:#a3a3a3,stroke-dasharray:5 3
```

The new inspection mode validates only the three allowlisted source files using the previously implemented bounded chunk scans. Its report is deterministic, with source acquisition information, software versions, processing settings and excluded filenames; the inspection timestamp is null so a repeated run yields identical bytes. The original historical inspection report retains its original timestamp and source fingerprints. The recommended reference check compares the three current development source fingerprints and sizes to that Phase 6.1 report before processing. The legacy report is used for acquisition provenance and fingerprints, without revisiting evaluation statistics or reading evaluation sales. The new output contains only the prepared development partition. All original source data, earlier development artifacts and the separately prepared holdout are preserved.

The orchestrator checks inspection, preprocessing, feature and backtest schema versions and declared scopes, selection identity and configuration, source-to-artifact checksums, feature definitions and fixed-origin availability annotations, preservation of source counts and targets, and temporal fold counts. The Phase 6.3 development loader now also validates the declared preprocessing schema and rejects a manifest path alias. Each stage retains its existing typed schema, source checks, read-back validation and feature/target separation. The final bundle records input file sizes and hashes, selected series, cohort characteristics, processing configuration, acquisition provenance, generated feature count, fold summaries and the SHA-256 and byte size of every output file. The original development, causal feature and fold checksums and manifests are additionally tied together by the stage manifests.

The complete run is generated in a temporary sibling directory and atomically published only after verification and a final recheck of the three source fingerprints. Identical configurations are regenerated on repeat execution and compared against the existing manifest and every generated artifact fingerprint. Incompatible parameters, incorrect input fingerprints, malformed manifests, missing files, unexpected files, checksum differences and partial output directories cause a failure; existing artifacts remain intact. The pipeline writes no duplicate training/validation Parquet files. Optional EDA reuses the existing reporting function and is captured as part of the bundle when enabled. Generated staging directories are automatically removed after failure.

### Reproduction commands and frozen cohorts

From the repository root, use the previously verified Python 3.14.2 research environment and pinned dependencies. No new packages were introduced.

```bash
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m ml.m5.pipeline --cohort lightweight --reference-inspection data/reports/m5-inspection.json
ml/.venv/bin/python -m ml.m5.pipeline --cohort diverse --series-count 100 --seed 0 --reference-inspection data/reports/m5-inspection.json
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

The default output roots are `data/processed/m5-pipeline-lightweight/` and `data/processed/m5-pipeline-diverse/`. Both contain `inspection.json`, `prepared/development/sales.parquet`, `prepared/manifest.json`, `features/features.parquet`, `features/manifest.json`, `backtest/folds.json`, `backtest/manifest.json` and the root `manifest.json`. Provide `--data-dir`, `--output-dir`, `--series-count`, `--seed`, `--sales-chunk-rows`, `--narrow-chunk-rows` or `--batch-series` for configurable runs. A reference inspection from the desired acquisition can be supplied via `--reference-inspection`, and when the acquisition date is known it may be supplied with `--acquired-on`. Use a separate output directory whenever the configuration changes. The reference used in the completed actual runs is the original verified Phase 6.1 report, which records the December 18, 2026 acquisition. Default chunks are 128 sales rows, 50,000 narrow records and eight series per preprocessing row group.

Charts are optional. The prior 20-series EDA report stays intact, and an optional integrated EDA run can be requested in a separate bundle:

```bash
ml/.venv/bin/python -m ml.m5.pipeline --cohort lightweight --reference-inspection data/reports/m5-inspection.json --eda --output-dir data/processed/m5-pipeline-lightweight-eda
```

The lightweight cohort retains the original deterministic lexicographic first store (`CA_1`) and its first 20 product identifiers. The independently generated diverse cohort uses `strata-round-robin-sha256-v1`, count 100 and seed 0. It groups all available validation product/store keys by `(store_id, category_id, department_id)` using metadata only. Within each stratum, items are ordered by SHA-256 of seed, store and item identifiers with lexical key tie-breaking. At each allocation, select the nonempty stratum with the fewest prior selections, then the least-represented category, then the least-represented store; the stratum key is the final deterministic tie-breaker. This prioritizes coverage across strata before adding further products, and distributes additional selections across categories and stores. The selected pairs are stored in stable `(store_id, item_id)` order. Neither target values nor future sales outcomes enter the allocation. Preprocessing recomputes the same selection from the normalized validation catalog and verifies it against the inspection report. The selection algorithm fails if the requested exact size exceeds the available series. Both actual cohort configurations and their full selected identities are frozen in the independent root manifests for Phase 7. The original lightweight development Parquet, feature Parquet and fold JSON fingerprints match the newly reproduced lightweight artifacts byte-for-byte; their new development-only lineage manifests are separate.

### Actual cohort characteristics

Both cohorts retain the same 1,913 development days, from 2011-01-29 through 2016-04-24, with no missing target observations or duplicate series/date keys. The diverse cohort has no product/store pair in common with the lightweight cohort in this frozen selection. It covers all ten stores, all three states, all three product categories and seven departments. Its deliberate allocation across categories and stores is designed for diagnostic diversity; the proportions are not estimates of the full M5 population.

| Measure | Lightweight | Diverse diagnostic |
| --- | ---: | ---: |
| Product/store series | 20 | 100 |
| Unique products | 20 | 99 |
| Stores | 1 | 10 |
| States | 1 | 3 |
| Categories | 1 | 3 |
| Departments | 1 | 7 |
| Daily observations | 38,260 | 191,300 |
| Recorded units sold | 76,789 | 170,501 |
| Recorded zero-sales observations | 21,085 (55.11%) | 137,214 (71.73%) |
| Missing selling-price observations | 3,738 (9.77%) | 44,695 (23.36%) |
| Generated features | 38 | 38 |

All missing-selling-price observations in both cohorts have absent weekly price keys; no present price keys with blank values were found. Missing values were retained without imputation. Warm-up missing counts for `lag_28` and the complete 28-day rolling features are 560 for the lightweight cohort and 2,800 for the diverse cohort. Each source and output schema matches the earlier research contract.

The diverse cohort contains exactly ten product/store series in each of `CA_1`–`CA_4`, `TX_1`–`TX_3` and `WI_1`–`WI_3`, yielding state allocations of CA 40, TX 30 and WI 30. The category and department allocation is as follows.

| Category | Department | Series |
| --- | --- | ---: |
| FOODS (34) | FOODS_1 | 14 |
| FOODS (34) | FOODS_2 | 10 |
| FOODS (34) | FOODS_3 | 10 |
| HOBBIES (33) | HOBBIES_1 | 18 |
| HOBBIES (33) | HOBBIES_2 | 15 |
| HOUSEHOLD (33) | HOUSEHOLD_1 | 18 |
| HOUSEHOLD (33) | HOUSEHOLD_2 | 15 |

Use the frozen [lightweight manifest](../data/processed/m5-pipeline-lightweight/manifest.json) (SHA-256 `c006945a1a2c547360b1907c00299980355f6d918d10afb50308d66fbde7601d`) and [diverse manifest](../data/processed/m5-pipeline-diverse/manifest.json) (SHA-256 `885f8f9cacdb95055e318e8c24817784fd284954d740f7b7648d1b4bbc5e1d14`) to identify these datasets in later comparisons. Changing sampling parameters or selected identities creates a different research cohort and requires a distinct manifest and separately labeled results. Do not modify these frozen selections after observing model results.

### Actual independent data and leakage verification

For the diverse cohort, an independent read of the selected validation CSV rows matched all 191,300 original sales quantities and product/store identifiers to the normalized Parquet. A separate lookup of the raw calendar file and selected weekly selling-price records matched all 191,300 dated joins, including event status, state-specific SNAP flags, exact decimal prices and absent price keys. Input and output counts, unique series/date keys, sequence completeness and original zeros were verified. The same source schema is used across both cohorts.

Independent NumPy lag and sliding-window calculations matched all 4,208,600 lag and rolling feature cells across the 100 series, including exact integer and null values and floating-point statistics. The maximum absolute sample standard deviation difference was approximately 1.11 × 10⁻¹² units. The relevant state SNAP and previous-day price features also matched the independent calculations. For every diverse series, feature generation using only its first 1,829 days matched the equivalent full-history prefix exactly. Replacing all later sales and recorded prices in memory also left that prefix unchanged, which verifies chronology and cross-series isolation. The diverse data contains 100 feature row groups, each representing one product/store series. The original lightweight lineage was verified separately against its existing inspection, preprocessing, feature and backtest manifests.

The three expanding-window definitions are shared across both cohorts:

| Fold | Origin | Validation dates | Lightweight train / validation | Diverse train / validation |
| --- | --- | --- | ---: | ---: |
| 1 | `d_1829`, 2016-01-31 | 2016-02-01 – 2016-02-28 | 36,580 / 560 | 182,900 / 2,800 |
| 2 | `d_1857`, 2016-02-28 | 2016-02-29 – 2016-03-27 | 37,140 / 560 | 185,700 / 2,800 |
| 3 | `d_1885`, 2016-03-27 | 2016-03-28 – 2016-04-24 | 37,700 / 560 | 188,500 / 2,800 |

The model inputs expose exactly 28 steps per series, with 1,680 distinct lightweight and 8,400 distinct diverse validation label keys across the folds. For all three diverse origins, an adversarial modification of the post-origin realized sales and precomputed sales lags produced changed scoring labels while leaving training inputs, training targets, fitted identity data and prediction inputs identical. That is in addition to the per-series recomputation and prefix checks and the earlier Phase 6.5 full-data verification across the lightweight cohort. The guarded `FoldPreprocessor` continues to reject future sales-derived, realized-price and unverified event or SNAP fields. It materializes only eligible historical rows and constructs deterministic calendar values separately from validation targets. No evaluation sales were read.

### Fixed Phase 7 evaluation protocol

The frozen cohort manifests, causal feature schema version 1, fold definitions and fixed-origin interface identify the evaluation inputs for future modeling. Follow the same protocol for every compared model:

1. Use the three listed expanding training windows and identical 28-day validation windows for each chosen cohort. Each origin is at the end of its recorded date. Use only observations through that origin, and fit any model-specific learned transformation within that fold. Preserve the original features, targets, zero quantities and missing values. The already implemented preprocessing retains the original numeric and categorical representations.
2. Supply `prepare_forecast_inputs` with the verified feature artifact and fold definition. Its training inputs and historical labels end at the origin, and its future inputs include product/store metadata from training, target date, deterministic date-based calendar fields, forecast origin and horizon step. Use the same information availability for each model. Future event/SNAP schedules and known-ahead prices require separately versioned provenance proving availability at or before the origin. Their retrospectively realized values remain outside prediction inputs.
3. Implement a direct-horizon or recursive forecasting approach in the later modeling phase. For a recursive implementation, update future lag, rolling and intermittency state using generated predictions, with the original observed history available only through the origin. For direct horizon estimation, construct each training example using its own eligible origin history and dated target. Never advance validation sales or prices into features during prediction. The Phase 6.4 per-date lag artifact alone cannot serve as a fixed-origin future feature matrix.
4. After genuine model predictions exist, align them to the separate `prepare_validation_targets` table by `(series_id, forecast_origin, date, horizon_step)`. Verify one prediction per expected key and comparable coverage. Evaluate the MAE, RMSE, WAPE and signed mean forecast bias definitions from [Phase 6.5](#evaluation-contract). Report both per-series and pooled aggregate results and per-horizon/fold coverage. WAPE is undefined when summed actual units are zero; report absolute errors, null metric and sample counts explicitly. Optional MASE uses each series' training-only mean absolute seven-day seasonal-naive difference for its own fold, excluding missing pairs; if that scale is unavailable or zero, report null and valid-series counts.
5. Label results with `lightweight` or `diverse`, the exact source and pipeline manifest fingerprints, the selected series identities, model/configuration version, fold origin and horizon. Compare models on the same cohort and rows with the same eligibility and information boundary. The lightweight cohort supports inexpensive iterative research; the deliberately stratified diagnostic cohort exposes a broader assortment of intermittency, category/store effects and missing-price coverage. Differences between their scores describe different evaluation populations and require separate interpretation; do not merge the scores into an unqualified population-wide performance claim.
6. Keep the final 28-day evaluation holdout sealed throughout feature development, training/validation and model selection. It is reserved for later evaluation once model selection is complete, using only information available at that final origin. No final holdout metrics or predictions have been produced in Phase 6.

### Resource usage and reproducibility

Both actual integrated pipelines ran twice and reproduced all eight artifacts per bundle byte-for-byte. Local timings were measured in fresh Python CLI processes and include source fingerprint checks, raw inspection, preprocessing, features, folds, validation and publication. The optional EDA stage was not invoked for these actual measurements. The existing complete EDA report remains available and the optional integrated reporting path passed synthetic execution tests. Independent acceptance verification is reported separately from the measured pipeline runs.

| Measure | Lightweight first | Lightweight repeat | Diverse first | Diverse repeat |
| --- | ---: | ---: | ---: | ---: |
| Execution time | 27.732 s | 27.474 s | 30.936 s | 31.520 s |
| Peak process RSS | 354.39 MiB | 329.38 MiB | 597.23 MiB | 569.56 MiB |
| Development Parquet | 176,148 bytes | 176,148 bytes | 821,557 bytes | 821,557 bytes |
| Feature Parquet | 1,628,904 bytes | 1,628,904 bytes | 6,590,661 bytes | 6,590,661 bytes |
| Complete bundle | 2,003,360 bytes | 2,003,360 bytes | 7,701,108 bytes | 7,701,108 bytes |

The measurements reflect local macOS arm64 execution, including Python, pandas and PyArrow residency, cached file access and ambient system activity. The wide development sales and prices are scanned in bounded chunks; only the selected cohort is reshaped and materialized. The feature pipeline writes a series at a time. The backtest loader verifies the selected development and feature tables and selects per-fold historical rows. Full-population processing and model training resource usage are unmeasured. Existing PyArrow macOS sandbox hardware-information warnings remain, with all pipeline and data correctness checks passing.

Before and after the actual diverse execution and both repeat runs, file size, inode, modification time and metadata change time matched for all 37 original source and earlier research artifact files checked. SHA-256 fingerprints also matched for 35 of those files, including the four raw files without evaluation targets, the original inspection, development and feature artifacts, fold definitions and EDA outputs. The two exceptions were the raw evaluation CSV and the processed holdout Parquet, verified solely by filesystem metadata so their sales bytes remained unread. The original lightweight Parquet and folds digests also exactly match the equivalent newly generated files. All 16 new bundle files passed manifest checksum verification, and all 53 actual raw and generated files checked are excluded by Git.

### Data security, licensing and future datasets workspace

The official source provenance and [competition research-use restrictions](https://www.kaggle.com/c/m5-forecasting-accuracy/rules) remain documented in the acquisition section. M5 is a private noncommercial research dataset under the accepted competition rules. Any future broader distribution or commercial use requires applicable permission. The original source and both processed bundles remain in ignored local directories, separate from operational data. They are neither production inventory records nor evidence of current stock or unmet demand.

The scoped static security audit checked tracked paths and relevant Git history paths, credential ignore rules, tracked-file patterns for long secret/JWT/private key identifiers, the production FastAPI router registrations, the inventory proxy and application references to research paths. The tracked data/history paths contain placeholders only; no actual M5 files, generated tables or Kaggle credentials were found there. Environment files, local credentials, research virtual environments and artifacts are ignored. No literal matching credential patterns were found in the tracked content scanned, with token values excluded from the audit output. The API includes system, catalog, stock movement, purchase and dashboard routes, with no dataset routes or research static-file mount. The API Docker build context is `./backend` and the runtime copies the application and migrations only. The PostgreSQL mount is the existing operational data volume. No M5 paths are exposed by the inspected production routes or frontend source. This is a scoped repository and configuration check, with no production database access, deployment or credential rotation.

Future Datasets workspace functionality must preserve the research/operational boundary and the [data science handoff](ARCHITECTURE.md#data-science-handoff). A future authorized dataset record should carry its workspace, source and license, immutable version and content fingerprint, file/schema validation and completeness information, date coverage and timezone, source product/location identifiers, explicit product mapping version, quantities and base units, observation cutoffs, feature availability and evaluation definitions. Authenticated, workspace-scoped metadata and access policies will be required before exposing any real dataset content. Dated sales, inventory movement and availability records must retain their distinct meanings. M5 files and their derived tables must retain the competition's research-access limitations. No production dataset upload, import or raw-data route was introduced.

### Final verification and handoff

All **100 ML regression tests** passed, including the previous 92 and eight focused pipeline integration tests, with `FutureWarning` treated as an error. The tests include deterministic stratification and category/store/department coverage, matching lightweight/diverse schemas, development-only file-access guards with invalid evaluation sentinels, alias rejection, raw source integrity, reference checksum and selection mismatches, incompatible preprocessing versions, corrupted or missing output artifacts, idempotent reruns, atomic failure cleanup, optional EDA generation and fixed-origin adversarial input checks. The actual two-cohort runs, independent raw quantity and calendar/price checks, all-series causal feature checks and three-fold adversarial checks completed successfully. Dependency consistency, actual artifact Git exclusions and Git diff checks passed. No operational application functionality changed.

Phase 6 now provides two reproducible, frozen private research cohorts, typed preserved observations, causal features, explicit information availability and reusable chronological fold and scoring contracts. The next modeling phase has a defined evaluation protocol. Model-specific feature construction, future known-ahead schedule provenance, model training, hyperparameter tuning, genuine forecast results, broader population evaluation and final holdout scoring remain future work.

## Phase 7.1 — Fixed-origin baseline forecasting and evaluation

### Implemented methods

All baselines forecast daily observed fulfilled unit sales for 28 calendar days from the fixed development forecast origin. They consume only recorded daily quantities in the historical prefix. Let `y_t` denote recorded units sold on date `t`, and let `o` denote the end of the forecast-origin day. The horizon step `h` ranges from 1 to 28. Four independently callable methods in `ml/m5/baselines.py` use the following formulas and explicit history requirements.

| Baseline | Forecast for step `h` | Missing/short-history policy |
| --- | --- | --- |
| Naïve (`naive`, v1) | Latest recorded quantity on or before `o`, repeated | Requires at least one recorded observation; trailing unknown dates are skipped when finding the most recent known quantity |
| Seasonal naïve (`seasonal_naive_7`, v1) | `y[o−6 + ((h−1) mod 7)]` | Requires a complete seven-calendar-day window ending at `o` |
| Seven-day moving average (`moving_average_7`, v1) | `(1/7) Σ y[t]` over `o−6` through `o` | Requires seven consecutive recorded days ending at `o` |
| 28-day moving average (`moving_average_28`, v1) | `(1/28) Σ y[t]` over `o−27` through `o` | Requires 28 consecutive recorded days ending at `o` |

Seasonal naïve repeats the seven quantities in their original date order four times, so the first forecast date has the same weekday as the first quantity in the preceding seven-day window. Each moving-average forecast is constant across its full horizon. Genuine zeros contribute to the means and may be the last observed quantity. Missing trailing calendar days invalidate any required complete window; a missing day is never implicitly converted to zero or skipped to shift the weekly alignment. Histories with invalid nonnumeric, negative, fractional, nonfinite or out-of-range quantities are rejected. Model outputs are checked for the exact 28-step length, finite values and nonnegative expected units. Predictions use Float64, preserving fractional expected quantities throughout scoring; actuals retain exact Int64 unit counts.

### Frozen evaluation inputs and information boundary

`ml/m5/baseline_evaluation.py` verifies the exact two pipeline manifest SHA-256 fingerprints frozen in Phase 6.6, the complete set of their artifacts, development-only lineage, schema versions, source/feature fingerprints, feature availability declarations, selected series and exact stored fold definitions. The command reads only identifier and date columns when constructing the fold contract. It projects `series_id`, `date` and `units_sold` from the verified feature Parquet with a date predicate ending at each origin to materialize the historical sales prefix. The baselines do not request past or future price columns, precomputed lags, rolling features or event/SNAP schedules. Their complete forecast is generated for every series and all four methods before the separate scoring-target read for that fold. File checksum verification reads opaque artifact bytes, while the model receives only the bounded sales history.

History contains dated, complete, contiguous observed series keys. The fixed-origin API rejects misaligned history, including rows dated after the origin. Then `format_validation_targets` reuses the Phase 6.5 scoring contract to identify separately read future labels. `ml/m5/evaluation.py` verifies both schemas, exact coverage for every model, the cohort and fold identifiers, model version and the full ordered `(series_id, forecast_origin, date, horizon_step)` scoring keys before attaching those labels. Neither validation actuals nor forecasts from later origins can update a fold's predictions. The evaluator rejects missing actual targets for either frozen actual cohort. Its generic metrics function can report missing-label coverage for future datasets; unknown labels are excluded from every error calculation without converting them to zeros.

| Fold | Forecast origin | Validation dates | Lightweight targets per model | Diverse targets per model |
| --- | --- | --- | ---: | ---: |
| 1 | 2016-01-31 (`d_1829`) | 2016-02-01 to 2016-02-28 | 560 | 2,800 |
| 2 | 2016-02-28 (`d_1857`) | 2016-02-29 to 2016-03-27 | 560 | 2,800 |
| 3 | 2016-03-27 (`d_1885`) | 2016-03-28 to 2016-04-24 | 560 | 2,800 |
| Total | | | 1,680 | 8,400 |

All series use the identical fixed three validation windows and 28-day horizon. The actual lightweight run completed before the diverse diagnostic run. Both frozen cohorts retained their original product/store selection. The experiment never opens the raw evaluation CSV or processed holdout sales partition. No raw CSV is parsed during baseline evaluation; only the verified development bundle is used. The production application, inventory and database are independent of these research experiments.

### Scoring and aggregation

The reusable evaluator computes these four metrics on matched forecast/actual observations. Let `e_i = prediction_i − actual_i` and let `N` be the number of scored labels in the requested group.

| Metric | Formula | Units and conventions |
| --- | --- | --- |
| MAE | `Σ abs(e_i) / N` | Units sold per daily observation |
| RMSE | `sqrt(Σ e_i² / N)` | Units sold per daily observation |
| WAPE | `Σ abs(e_i) / Σ actual_i` | Fraction, displayed below as a percentage; null if summed actual units are zero |
| Signed forecast bias | `Σ e_i / N` | Units sold per daily observation; positive indicates overforecast |

Metrics are pooled directly from observation-level errors independently for each cohort/model, fold, horizon step and individual series. Observations have equal weight within each group, including zeros. Pooled RMSE is calculated from pooled squared errors, and WAPE from the ratio of pooled error and target sums. Undefined per-series WAPE remains null even when absolute forecast errors are zero. Errors from zero-total series still enter cohort-level error sums, and individual WAPE ratios are never averaged to obtain pooled WAPE. When no recorded labels are available all four metrics are undefined; counts and error sums remain available. The CSV tables retain `observations`, `scored_rows`, `missing_actuals`, `actual_units_total`, `absolute_error_sum`, `squared_error_sum` and `signed_error_sum` alongside the four metrics. WAPE values may exceed 100%; WAPE does not provide an accuracy percentage. Scores are descriptive of actual observed unit-sales forecasts over these cohorts and periods.

### Actual pooled development results

The 1,680 lightweight labels contain 3,069 units sold and 812 recorded zeros across all three folds. The 8,400 diverse labels contain 11,490 units sold and 4,873 zeros. All labels are recorded, and each of the four methods is evaluated on exactly the same label keys. There are 6,720 lightweight and 33,600 diverse scored prediction rows.

**Lightweight cohort (20 series)**

| Baseline | MAE | RMSE | WAPE | Signed bias |
| --- | ---: | ---: | ---: | ---: |
| Naïve | 2.2518 | 4.1126 | 123.26% | +0.7732 |
| Seasonal naïve (7) | 1.9601 | 3.9774 | 107.30% | +0.2351 |
| Moving average (7) | 1.7281 | 3.3001 | 94.60% | +0.2351 |
| Moving average (28) | 1.5848 | 2.7782 | 86.75% | +0.0964 |

**Diverse diagnostic cohort (100 series)**

| Baseline | MAE | RMSE | WAPE | Signed bias |
| --- | ---: | ---: | ---: | ---: |
| Naïve | 1.3288 | 3.0088 | 97.15% | +0.2421 |
| Seasonal naïve (7) | 1.2464 | 2.6231 | 91.12% | −0.0188 |
| Moving average (7) | 1.0824 | 2.2158 | 79.13% | −0.0188 |
| Moving average (28) | 1.0446 | 2.0186 | 76.37% | −0.0182 |

These are actual experimental baseline results, not full-population M5 estimates or final model selection. Seasonal naïve reduces pooled MAE relative to simple naïve on both cohorts. The moving-average methods have lower pooled MAEs in these particular validation windows, with the 28-day mean registering the lowest pooled MAE and RMSE on both cohorts. Daily fluctuations and intermittent observed sales can make repeating a single day or a single week noisy; averaging can smooth those fluctuations. The observed comparison alone cannot establish the existence or strength of weekly seasonality after accounting for product mix, calendar effects and changing activity. Seasonal and moving-average variants using the same seven-day history have identical pooled bias because their forecast sums over a whole 28-day horizon are equal, although their daily error distributions differ. The diagnostic cohort has lower absolute mean daily sales per scored observation (1.368 versus 1.827 units) and a higher zero share (58.01% versus 48.33%). These differences affect comparisons of pooled errors across cohorts. Use each cohort's own baseline scores when evaluating later models.

### Results by fold and horizon

Each fold's MAE below pools errors over all series and 28 forecast steps. The [lightweight fold metrics](../ml/artifacts/m5-baselines/lightweight/fold_metrics.csv) and [diverse fold metrics](../ml/artifacts/m5-baselines/diverse/fold_metrics.csv) contain all four metrics and exact counts for each of the 24 cohort/model/fold combinations.

| Cohort | Baseline | Fold 1 MAE | Fold 2 MAE | Fold 3 MAE |
| --- | --- | ---: | ---: | ---: |
| Lightweight | Naïve | 3.0196 | 1.8982 | 1.8375 |
| Lightweight | Seasonal naïve (7) | 2.3732 | 1.7446 | 1.7625 |
| Lightweight | Moving average (7) | 2.1166 | 1.4819 | 1.5860 |
| Lightweight | Moving average (28) | 1.8307 | 1.5474 | 1.3761 |
| Diverse | Naïve | 1.3579 | 1.2279 | 1.4007 |
| Diverse | Seasonal naïve (7) | 1.2036 | 1.2529 | 1.2829 |
| Diverse | Moving average (7) | 1.0344 | 1.0608 | 1.1521 |
| Diverse | Moving average (28) | 1.0134 | 1.0565 | 1.0639 |

Forecast errors vary by origin. The seven-day mean has a lower lightweight fold-2 MAE (1.4819 units) than the 28-day mean (1.5474). The diverse fold-3 naïve RMSE is 3.5635 units versus 2.5346 in fold 2, showing that the error distribution and volatility of larger misses also change over time. The pooled ranking does not establish consistent per-series or per-fold superiority under future conditions.

The full [lightweight horizon metrics](../ml/artifacts/m5-baselines/lightweight/horizon_metrics.csv) and [diverse horizon metrics](../ml/artifacts/m5-baselines/diverse/horizon_metrics.csv) each contain 112 rows (four models × 28 steps). At each horizon step there are 60 lightweight and 300 diverse labels pooled across the three origins. Selected per-horizon pooled MAEs are shown below; the chart and tables retain every intermediate step.

| Cohort | Baseline | Step 1 | Step 7 | Step 14 | Step 21 | Step 28 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lightweight | Naïve | 2.167 | 2.000 | 2.467 | 2.333 | 2.250 |
| Lightweight | Seasonal naïve (7) | 2.133 | 2.000 | 2.467 | 2.333 | 2.250 |
| Lightweight | Moving average (7) | 1.838 | 1.571 | 1.814 | 1.862 | 1.712 |
| Lightweight | Moving average (28) | 1.767 | 1.636 | 1.676 | 1.515 | 1.546 |
| Diverse | Naïve | 1.250 | 1.270 | 1.397 | 1.250 | 1.320 |
| Diverse | Seasonal naïve (7) | 1.170 | 1.270 | 1.397 | 1.250 | 1.320 |
| Diverse | Moving average (7) | 0.999 | 1.153 | 1.125 | 1.181 | 1.137 |
| Diverse | Moving average (28) | 0.956 | 1.097 | 1.127 | 1.141 | 1.136 |

Naïve and seasonal naïve have exactly matching errors at steps 7, 14, 21 and 28 because the periodic forecast returns to the last observed day's quantity on those steps. Horizon MAE fluctuates instead of increasing monotonically; the diverse 28-day average ranges from 0.9039 to 1.3246 units across the 28 steps. The lightweight 28-day average ranges from 1.1804 to 2.3899. Each point reflects the actual labels on a specific relative horizon across all three origins, not updated forecasts or evidence that any method receives intervening sales.

### Per-series variation and plotted examples

The [lightweight series metrics](../ml/artifacts/m5-baselines/lightweight/series_metrics.csv) contain 80 rows (20 series × four methods), and the [diverse series metrics](../ml/artifacts/m5-baselines/diverse/series_metrics.csv) contain 400 rows. For the lightweight 28-day moving average, per-series MAE ranges from 0.3359 to 5.6097 units (median 1.0782), compared with 0 to 6.4039 (median 0.6603) in the diverse cohort. Diverse naïve errors range from 0 to 13.1786 units. The wide within-cohort spread motivates examining product-level patterns and evaluating future models at series and aggregate levels. Two diverse series (`HOBBIES_2_110_TX_2`, `HOBBIES_2_141_TX_1`) have zero actual units across the three validation windows. Their eight series/model WAPE entries are correctly null. They remain in the pooled absolute/squared/signed errors and sample counts.

The example selection was frozen from observed first-fold historical sales alone, before accessing its scoring labels. Rank series by zero-sales fraction through `d_1829`, choose the least and most zero-heavy distinct series with lexical identifier tie-breaking, and show both for all three origins and all four methods. The figures include the trailing 28 historical days, a shaded forecast window and actual validation outcomes for later comparison. Coincident forecast lines overlap when methods predict equal values.

| Cohort | Least zero-heavy historical example | Most zero-heavy historical example |
| --- | --- | --- |
| Lightweight | `FOODS_1_018_CA_1` (2.90% history zeros) | `FOODS_1_010_CA_1` (88.08% history zeros) |
| Diverse | `HOUSEHOLD_1_272_WI_3` (24.11% history zeros) | `HOBBIES_2_031_WI_2` (98.85% history zeros) |

The diverse least-zero-heavy example nevertheless experiences a recent near-zero sales history around the first two origins and positive sales later. Its figure illustrates that a long-run sales frequency descriptor may not capture a recent regime change. The most-zero-heavy example illustrates rare sales and repeated zero or small positive expected quantities. These choices depend solely on origin-known history rather than error performance. None of these observations establishes stockouts, changes in availability or lost/unconstrained demand.

| Cohort | Forecast-versus-actual charts | Horizon MAE chart |
| --- | --- | --- |
| Lightweight | [Least zero-heavy](../ml/artifacts/m5-baselines/lightweight/least-zero-heavy.png), [most zero-heavy](../ml/artifacts/m5-baselines/lightweight/most-zero-heavy.png) | [All 28 steps](../ml/artifacts/m5-baselines/lightweight/horizon-mae.png) |
| Diverse | [Least zero-heavy](../ml/artifacts/m5-baselines/diverse/least-zero-heavy.png), [most zero-heavy](../ml/artifacts/m5-baselines/diverse/most-zero-heavy.png) | [All 28 steps](../ml/artifacts/m5-baselines/diverse/horizon-mae.png) |

### Reproduction, artifact lineage and resource usage

Run with the Phase 6 pinned ML environment and the original frozen pipeline bundles (no additional dependencies):

```bash
ml/.venv/bin/python -m ml.m5.baseline_evaluation --cohort lightweight
ml/.venv/bin/python -m ml.m5.baseline_evaluation --cohort diverse
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

Each run creates a private, Git-excluded directory `ml/artifacts/m5-baselines/<cohort>/`. It contains scored `predictions.parquet` (cohort, model and version, fold, series, forecast origin, target date, step, Float64 prediction and scoring-only Int64 actual), `aggregate_metrics.csv`, `fold_metrics.csv`, `horizon_metrics.csv`, `series_metrics.csv`, the three figures, deterministic `manifest.json`, and separate variable `execution.json`. The manifest includes the exact original cohort pipeline SHA-256, upstream artifact fingerprints, frozen identifiers and folds, baseline/version information, formulas and missing-data rules, prediction schema, metric/aggregation definitions, sample coverage, example selection, environment versions and every prediction/metric/chart artifact's checksum and byte size. The latest run's elapsed time, UTC timestamps, peak process RSS and size are recorded separately in `execution.json`, which is excluded from deterministic manifest checksums. Use `--bundle-dir` to point to a verified byte-identical frozen bundle and `--output-dir` to choose a different results directory. The committed experiment definition pins the two original manifest hashes so an unrelated, changed or corrupted cohort cannot silently replace the evaluation inputs. Each output is staged and verified before publication, and repeated identical inputs reuse artifacts only after checksum comparison.

| Artifact | Lightweight | Diverse |
| --- | --- | --- |
| Experiment manifest | [manifest.json](../ml/artifacts/m5-baselines/lightweight/manifest.json) | [manifest.json](../ml/artifacts/m5-baselines/diverse/manifest.json) |
| Prediction and label table | [predictions.parquet](../ml/artifacts/m5-baselines/lightweight/predictions.parquet) | [predictions.parquet](../ml/artifacts/m5-baselines/diverse/predictions.parquet) |
| Pooled scores | [aggregate_metrics.csv](../ml/artifacts/m5-baselines/lightweight/aggregate_metrics.csv) | [aggregate_metrics.csv](../ml/artifacts/m5-baselines/diverse/aggregate_metrics.csv) |
| Latest execution | [execution.json](../ml/artifacts/m5-baselines/lightweight/execution.json) | [execution.json](../ml/artifacts/m5-baselines/diverse/execution.json) |

| Measured local macOS arm64 evaluation | Lightweight first | Lightweight repeat | Diverse first | Diverse repeat |
| --- | ---: | ---: | ---: | ---: |
| Execution time | 0.945 s | 0.793 s | 1.844 s | 1.794 s |
| Peak process RSS | 185.77 MiB | 184.16 MiB | 232.28 MiB | 233.06 MiB |
| Prediction Parquet bytes | 6,002 | 6,002 | 13,217 | 13,217 |
| Total deterministic output bytes | 667,394 | 667,394 | 641,345 | 641,345 |

These measured function runtimes include frozen artifact verification, all forecasts, scoring, CSVs, charts, publication and output checks after Python module import. Peak RSS includes the process's Python libraries. All nine deterministic artifacts per cohort (manifest included) were reproduced byte-for-byte in two fresh CLI processes. Variable execution metadata is deliberately excluded from these byte comparisons. The smaller diverse bundle despite more prediction rows reflects differing plot compression and figure content. The local measurements vary with caching and rendering and exclude the earlier source pipeline generation and independent acceptance audit. Full-population baseline costs remain unmeasured.

### Verification, limitations and Phase 7.2 handoff

All 123 ML regression tests passed, including the existing 100 and 23 new baseline/evaluation tests, with `FutureWarning` treated as an error. The new tests cover exact formulas and weekly alignment, fixed-origin means and fractional quantities, all-zero histories, insufficient and missing observations, invalid values, forecast length and finite nonnegative checks, pooled error metrics including zero denominators, observation/fold/horizon/series coverage, key alignment, ordering, frozen artifact tampering, deterministic reruns, separate scoring access, and adversarial validation/future target mutation. Synthetic full-development and truncated-history forecasts matched for all three origins; altered future observations changed scoring labels while leaving forecasts unchanged. Integration tests verify that the origin-history read occurs before forecast generation and the scoring-label read follows it, that only the three dated sales columns are requested, and that the holdout path is never opened. All new and previous tests use synthetic fixtures; the two actual runs and their independent checks were executed separately.

An independent acceptance check verified every one of the 40,320 scored predictions against formulas calculated directly from the original normalized development sales through each origin. All original series/date keys, forecast steps and integer validation targets matched exactly. It recomputed every aggregate, fold, horizon and per-series metric row independently from the exported prediction table, including null WAPE for the two zero-total diverse series. All six plots were visually reviewed. Metadata of all 53 original source and earlier artifact files matched before and after the diverse run and repeat executions, and 51 corresponding content fingerprints matched. The raw evaluation CSV and processed holdout Parquet were checked through metadata only. Dependency consistency and Git exclusions passed. PyArrow's known local sandbox hardware-information warnings did not affect generation or evaluation.

These results identify transparent reference methods for later comparisons. The cohorts differ in scale, product mix and intermittency, and the diagnostic selection is not population-representative. M5 measures observed fulfilled sales; there are no reliable stock-availability or unconstrained-demand targets in this experiment. The methods assume recent history is relevant to the next 28 dates, make no price or event adjustments, and are susceptible to changes in sales regimes and intermittent observations. No final model has been selected from these results.

For Phase 7.2, any LightGBM development should consume the same frozen cohort manifests and exact fixed-origin folds, using the Phase 6.5 historical availability contract and the shared `(series_id, forecast_origin, date, horizon_step)` evaluation keys in `ml/m5/evaluation.py`. Construct direct-horizon training/validation features or a recursive state update using only data and predictions available at the relevant origin; never use the retrospectively realized later validation lags, actuals, or prices. Fit any needed learned transformations using the fold's training information alone. Keep predictions finite/nonnegative and preserve fractional units. Use the same scoring definitions, coverage, cohort identifiers and reproducible prediction/metric artifact structure for comparison. New known-ahead covariates require separately documented issue-time provenance. Freeze the final model-selection protocol before touching final holdout sales; the final holdout remains sealed in this phase. LightGBM installation, training, hyperparameter work, selection and production integration remain deferred.

## Phase 7.2 — LightGBM direct multi-horizon forecasting

### Environment and model strategy

LightGBM is the first fitted machine learning model in this research pipeline. Its histogram-based gradient-boosted trees support nonlinear relationships among tabular historical sales, calendar, product/store and horizon variables, native categorical handling and numeric missing values. The native training API lets us fit the regression model without introducing scikit-learn or a neural-network framework. [LightGBM Python API](https://lightgbm.readthedocs.io/en/stable/Python-Intro.html) · [Categorical and missing-value handling](https://lightgbm.readthedocs.io/en/stable/Advanced-Topics.html)

The existing isolated Python 3.14.2 macOS ARM64 environment successfully installed the official `lightgbm==4.7.0` wheel with `scipy==1.17.1` and required `narwhals==2.31.0`, while retaining NumPy 2.3.5 and the previous pins. The macOS native library required OpenMP; Homebrew installed the single `libomp` 23.1.2 runtime without updating other packages. Native library import, deterministic synthetic training (identical serialized models), finite predictions and native reload equivalence passed before implementation proceeded. `pip check` passed. The runtime and Python packages remain separate from FastAPI. [LightGBM 4.7.0 package and macOS installation](https://pypi.org/project/lightgbm/4.7.0/) · [SciPy 1.17.1 wheel](https://pypi.org/project/scipy/1.17.1/)

The model is a **global direct multi-horizon regressor** per cohort and fold. It learns one mapping across all eligible product/store histories and all 28 horizon steps. A supervised sample consists of a series identifier, a dated origin `o`, a horizon `h` from 1 through 28, causal historical information through `o`, deterministic calendar fields for target date `o + h`, and the observed sales label on that target date. A target is usable in training only when its complete 28-day origin block lies inside the fold's permitted history. During inference, the historical information is held fixed across the 28 future rows, with horizon and date-derived fields varying. All predictions are produced together, without recursive updates or access to the intervening actual sales. The existing `FoldDefinition`, frozen cohort loader and scoring utilities are reused. The scoring labels for each validation window are loaded separately only after model fitting, full-horizon prediction and native model reload verification for that fold.

### Origin-anchored feature construction and availability

The new `ml/m5/direct.py` builds a strict historical projection from the verified causal feature Parquet, using a date filter at the fold origin. It reads only the series/date keys, observed quantity, static identity and three historical price fields. Its history schema rejects later dates, mismatched series/date keys and extra precomputed sales-feature columns. No realized target-date prices, events or SNAP flags are projected into model inputs. No evaluation holdout rows are opened.

The Phase 6.4 historical-sales calculation is factored into a shared causal function with separate one-step and origin-inclusive modes. The previous one-step feature convention is preserved. For direct forecasting, row `o` summarizes observations through the end of day `o` and is used for all target horizons from that origin. For example, the origin's 28-day mean covers `o−27` to `o` regardless of whether the target is `o+1` or `o+28`. Historical price information is taken from the Phase 6.4 origin row's previous-day values, supported by the origin-history availability assumption. That row's `price_lag_1` refers to `o−1`, while its relative change compares `o−1` with `o−2`. Prices observed at later dates and future price schedules remain unavailable. Missing prices retain their null representation and indicator; no forward filling or synthetic price values enter the model.

The direct input matrix has 29 columns. Its manifest records a typed feature list, exact availability classifications, definitions, missing conventions and per-fold category vocabulary.

| Feature group | Included fields and definitions | Count |
| --- | --- | ---: |
| Static categorical identities | `series_id`, `item_id`, `store_id`, `category_id`, `department_id`; original observed training identities | 5 |
| Origin sales lags | `origin_lag_1`, `_7`, `_14`, `_28`; sales on `o`, `o−6`, `o−13`, `o−27` respectively | 4 |
| Origin rolling means | `origin_rolling_mean_7`, `_14`, `_28`, trailing calendar windows ending at `o` | 3 |
| Origin rolling variability | `origin_rolling_std_7`, `_28` using sample standard deviation (`ddof=1`) | 2 |
| Origin intermittent windows | `origin_rolling_zero_ratio_7`, `_28`, fraction of recorded zero quantities in complete trailing windows | 2 |
| Origin expanding history | `origin_historical_observed_days`, `origin_historical_zero_ratio`, `origin_days_since_last_positive`, `origin_historical_nonzero_mean`, all measured through `o` | 4 |
| Previously observed price | `origin_price_lag_1`, `origin_price_lag_1_missing`, `origin_price_relative_change_1d` from the origin row | 3 |
| Direct forecast horizon | `horizon_step` in 1–28 | 1 |
| Target-date calendar | `target_day_of_week`, `target_day_of_month`, `target_month`, `target_week_of_year`, `target_is_weekend`, calculated from `o+h` | 5 |

The lag names retain the Phase 6 relative convention with respect to the first forecast date (`o+1`). Rolling windows require all daily quantities to be present; incomplete windows yield NaN. The expanding observed-day count and zero ratio exclude missing observations. The days-since-last-positive statistic is measured relative to the origin, with zero when the current day records positive sales and missing when no positive sale has been recorded. The nonzero mean is null before the first positive sale. All-zero observed windows yield genuine zero sales means and variability and a zero ratio of one. The matrix uses Float32 numeric storage and nonnegative integer-coded categorical fields; native default missing handling preserves numeric NaN and treats negative category codes as missing. [LightGBM missing/categorical semantics](https://lightgbm.readthedocs.io/en/stable/Advanced-Topics.html)

Static categorical dictionaries are sorted and fitted independently within each fold from identities with eligible training examples. An unseen identity value is encoded as `-1`, without modifying that dictionary. Stable original names remain the scoring keys. State ID is redundant with store metadata for these cohorts. We exclude provenance-only identifiers, target-date sales-derived features, target-date price features, event/SNAP schedules without issue-date evidence, and unused rolling extrema/counts. The target calendar is derived directly from dates rather than joining features on the target date. No features are globally scaled, encoded by target outcome, or imputed. Feature rows contain no actual sales label column. Training labels remain separately stored exact Int64 values until passed to the native regression API; scoring labels remain Int64 and predictions Float64.

### Deterministic training examples and fixed configuration

The training origin stride was fixed **before** comparing models: every eight calendar days beginning on `d_28`, independently within each series of each fold. The eight-day cadence rotates across weekday origins while lowering memory and training cost compared with training on every day. Its first eligible origin has a 28-day trailing history. A sampled origin must have 28 subsequent dated labels all within that fold's training cutoff. If one of those labels is missing, omit the complete training block, keeping equal horizon coverage across the remaining blocks. Missing history within eligible blocks remains NaN. None of the actual sampled blocks needed omission. The training matrix is allocated once for the exact eligible row count as Float32; each series's anchor row is repeated across its 28 targets and calendar-date fields are generated independently. The supervised labels are stored in a separate Int64 array. Compact origin-day and series-index arrays identify the 28-row blocks, which avoid constructing per-example strings or data-heavy joined tables.

| Fold | Cutoff | Candidate origin days on eight-day grid | Latest training label | Lightweight examples | Diverse examples |
| --- | --- | --- | --- | ---: | ---: |
| 1 | `d_1829` | `d_28` … `d_1796` | `d_1824` | 124,320 | 621,600 |
| 2 | `d_1857` | `d_28` … `d_1828` | `d_1856` | 126,560 | 632,800 |
| 3 | `d_1885` | `d_28` … `d_1852` | `d_1880` | 128,240 | 641,200 |
| Total across independently fitted folds | | | | 379,120 | 1,895,600 |

The training matrices contain 222, 226 and 229 complete origin blocks per series across folds 1–3. Each block contributes 28 distinct horizon examples. Counts across folds are repeated expanding training examples, not counts of unique raw observations. The largest actual lightweight feature matrix is 14,875,840 bytes, and the largest diverse matrix is 74,379,200 bytes; the corresponding target label arrays are 1,025,920 and 5,129,600 bytes. Total process memory also includes the original selected history, NumPy/pandas/Arrow arrays, native LightGBM dataset/histogram buffers and reports. The entire M5 population remains unmaterialized.

The fixed native CPU configuration uses L2 regression, as implemented by LightGBM's `regression` objective with GBDT, learning rate 0.05, 120 boosting rounds, maximum 31 leaves, maximum depth 6, minimum 100 training observations per leaf, L2 regularization 1.0, maximum numeric bin setting 63, seed 42, two threads, `deterministic=True` and `force_col_wise=True`. Other parameters retain native defaults, including enabled missing handling and genuine zero values. The deterministic/column-wise pairing follows LightGBM's documented CPU configuration. [LightGBM parameter reference](https://lightgbm.readthedocs.io/en/stable/Parameters.html)

The same parameters and stride were used for both cohorts and all six fits. Every actual model completed 120 boosting iterations. No validation dataset was supplied to `lightgbm.train` and there was no early stopping, hyperparameter search or validation-driven parameter change. Native text `Booster.save_model` files are reloaded with `Booster(model_file=...)`; the reload must reproduce the complete predicted vector. Finite negative regression outputs would be clipped at zero, retaining all fractional positive values. No negative predictions occurred in the six measured actual forecasts. The original baseline manifests, predictions, scores and figures remain unchanged.

### Actual development-only performance

The experiment reused the frozen Phase 6.6 manifest fingerprints and the Phase 7.1 reference predictions, verifying baseline manifest and artifact hashes before training and decoding the baseline scoring rows only after all new predictions were generated. The shared `evaluation.py` contract checks identical scoring keys, original target quantities and model coverage, and independently recomputes the existing aggregate baseline metrics to check consistency. The evaluation windows, scoring labels and dates remain identical. Each model has 1,680 lightweight or 8,400 diverse validation predictions; the metric tables retain the original four baseline rows alongside the new LightGBM rows. The LightGBM `predictions.parquet` contains only the new model's predictions and actual scoring labels. MAE and RMSE are measured in units sold per daily observation, WAPE is a pooled absolute-error ratio shown as a percentage, and signed bias is prediction minus actual. Null WAPE for zero-total series remains undefined and no errors are averaged as ratios across series.

| Cohort | Model | MAE | RMSE | WAPE | Signed bias |
| --- | --- | ---: | ---: | ---: | ---: |
| Lightweight | Naïve | 2.2518 | 4.1126 | 123.26% | +0.7732 |
| Lightweight | Seasonal naïve (7) | 1.9601 | 3.9774 | 107.30% | +0.2351 |
| Lightweight | MA(7) | 1.7281 | 3.3001 | 94.60% | +0.2351 |
| Lightweight | MA(28) | 1.5848 | 2.7782 | 86.75% | +0.0964 |
| Lightweight | LightGBM direct | 1.7738 | 3.0843 | 97.10% | +0.3017 |
| Diverse | Naïve | 1.3288 | 3.0088 | 97.15% | +0.2421 |
| Diverse | Seasonal naïve (7) | 1.2464 | 2.6231 | 91.12% | −0.0188 |
| Diverse | MA(7) | 1.0824 | 2.2158 | 79.13% | −0.0188 |
| Diverse | MA(28) | 1.0446 | 2.0186 | 76.37% | −0.0182 |
| Diverse | LightGBM direct | 1.0219 | 1.9050 | 74.71% | −0.0307 |

Relative error reduction is `(MA28 error − LightGBM error) / MA28 error`, using unrounded measured values; a negative value indicates regression. Measured directly against MA(28):

| Cohort | MAE reduction | RMSE reduction | WAPE reduction | WAPE change |
| --- | ---: | ---: | ---: | ---: |
| Lightweight | −11.93% | −11.02% | −11.93% | +10.35 percentage points |
| Diverse | +2.17% | +5.63% | +2.17% | −1.66 percentage points |

The fitted model regressed relative to the 28-day mean on the lightweight cohort and had a larger positive pooled bias. The diverse diagnostic cohort shows a modest pooled error reduction with slightly more negative bias. These are development-validation observations on deliberately selected cohorts; neither result establishes population-wide superiority or final model selection. The lightweight series-level MAE improved for 12 of 20 series and worsened for eight, while its pooled results worsened because the errors for some series increased by larger amounts. Diverse series-level MAE improved for 55 series and worsened for 45. Lower diverse pooled RMSE suggests smaller large errors on those dates, but the evaluation supplies limited evidence across only three origins. No model parameters were changed after observing either result.

### Fold and horizon behavior

| Cohort | Fold | LightGBM MAE | LightGBM RMSE | LightGBM WAPE | LightGBM bias | MA(28) MAE |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lightweight | 1 | 1.8816 | 3.2382 | 103.81% | +0.2066 | 1.8307 |
| Lightweight | 2 | 1.8049 | 3.2075 | 92.82% | +0.2341 | 1.5474 |
| Lightweight | 3 | 1.6347 | 2.7863 | 94.87% | +0.4644 | 1.3761 |
| Diverse | 1 | 1.0132 | 1.9443 | 75.61% | −0.0258 | 1.0134 |
| Diverse | 2 | 1.0179 | 1.8991 | 72.04% | −0.0912 | 1.0565 |
| Diverse | 3 | 1.0347 | 1.8708 | 76.60% | +0.0250 | 1.0639 |

The lightweight model has higher MAE on each fold than the 28-day mean. Diverse MAE is close to the baseline in fold 1 and improves more in folds 2 and 3. The complete fold tables include all five methods and all metrics. Each per-horizon metric table contains five models × 28 steps; every lightweight step pools 60 observations and every diverse step 300. Selected pooled MAEs are below.

| Cohort | Method | Step 1 | Step 7 | Step 14 | Step 21 | Step 28 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lightweight | LightGBM direct | 1.8820 | 1.7300 | 2.0207 | 1.8008 | 1.8346 |
| Lightweight | MA(28) | 1.7673 | 1.6363 | 1.6756 | 1.5149 | 1.5458 |
| Diverse | LightGBM direct | 0.8992 | 1.0494 | 1.1793 | 1.1835 | 1.1306 |
| Diverse | MA(28) | 0.9563 | 1.0968 | 1.1270 | 1.1408 | 1.1358 |

The diverse model has lower MAE at the displayed steps 1, 7 and 28, but higher at steps 14 and 21. Its actual horizon-specific MAE ranges from 0.8300 to 1.2630 units; the lightweight model ranges from 1.3254 to 2.5239 units. Variation by horizon and origin warrants comparing the complete horizon and per-series results in later modeling phases. The diverse cohort's two all-zero validation series still have undefined per-series WAPE for every model, including LightGBM, while their absolute, squared and signed errors enter pooled metrics.

### Feature importance and forecast examples

The native model files report total split gain and number of uses for every feature and cohort/fold. Pooling each feature's raw gains across the three fitted models within its own cohort gives the following leading gain shares. LightGBM defines split count and gain importance as the feature's usage count and total gain of its splits respectively. [Booster feature importance API](https://lightgbm.readthedocs.io/en/stable/pythonapi/lightgbm.Booster.html)

| Feature | Lightweight share of total gain | Diverse share of total gain |
| --- | ---: | ---: |
| `origin_rolling_mean_28` | 69.37% | 50.59% |
| `origin_rolling_mean_14` | 7.15% | 18.97% |
| `origin_rolling_mean_7` | 3.12% | 10.98% |
| `series_id` | 2.72% | 5.57% |
| `target_day_of_week` | 3.51% | 2.93% |
| `target_week_of_year` | 3.17% | 1.65% |

Historical rolling means contribute the largest gain shares. The model can also split by horizon-specific calendar, history and identities. Importance reflects optimization inside the training objective and is model- and configuration-dependent. Correlated rolling summaries and identifiers can substitute for each other, and gain importance does not establish causation or the feature's usefulness on unseen validation targets. The metric comparisons above provide the separate evidence of validation performance. No features have been added or removed based on these importance scores.

The charts retain the exact first-fold-training-history least/most zero-heavy series selection from Phase 7.1, and plot both direct LightGBM and MA(28), observed trailing history, the fixed origin and separate realized scoring observations for all three folds. This avoids a favorable model-dependent selection. All six figures were visually reviewed. The two illustrative diverse histories again show long zero-sales stretches and sales reactivation, where the direct model produces small continuous expectations before later observed positive quantities. That pattern cannot establish stockouts, future price changes or unmet demand.

| Cohort | Forecast vs observed | Horizon pooled MAE |
| --- | --- | --- |
| Lightweight | [Least zero-heavy](../ml/artifacts/m5-lightgbm/lightweight/least-zero-heavy.png), [most zero-heavy](../ml/artifacts/m5-lightgbm/lightweight/most-zero-heavy.png) | [28 steps](../ml/artifacts/m5-lightgbm/lightweight/horizon-mae.png) |
| Diverse | [Least zero-heavy](../ml/artifacts/m5-lightgbm/diverse/least-zero-heavy.png), [most zero-heavy](../ml/artifacts/m5-lightgbm/diverse/most-zero-heavy.png) | [28 steps](../ml/artifacts/m5-lightgbm/diverse/horizon-mae.png) |

### Reproduction and resource measurements

From the repository root, install the pinned packages in the existing research environment. The official native macOS wheel requires OpenMP; on macOS with Homebrew the runtime setup command is `brew install libomp`.

```bash
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python -m ml.m5.lightgbm_evaluation --cohort lightweight
ml/.venv/bin/python -m ml.m5.lightgbm_evaluation --cohort diverse
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

Default input bundles and baseline reference directories are identical to Phase 7.1. The CLI supports `--bundle-dir` and `--baseline-dir` for byte-identical copies of the pinned inputs and `--output-dir` for a separate experiment. `--origin-stride` is configurable for a separately versioned experiment; the Phase 7.2 results use the frozen eight-day stride. The artifact manifest binds the configuration and hashes every deterministic output. Reruns regenerate the models and results and compare bytes, retaining the existing outputs if identical. Variable telemetry is recorded in a separate `execution.json`. Different configurations need a different output directory. No pickle/joblib objects are generated; each fold uses native LightGBM text model format with the recorded ordered feature schema and training-only category vocabulary.

| Artifact | Lightweight | Diverse |
| --- | --- | --- |
| Experiment lineage and fold configuration | [manifest.json](../ml/artifacts/m5-lightgbm/lightweight/manifest.json) | [manifest.json](../ml/artifacts/m5-lightgbm/diverse/manifest.json) |
| Native models | [Fold 1](../ml/artifacts/m5-lightgbm/lightweight/fold_1.txt), [fold 2](../ml/artifacts/m5-lightgbm/lightweight/fold_2.txt), [fold 3](../ml/artifacts/m5-lightgbm/lightweight/fold_3.txt) | [Fold 1](../ml/artifacts/m5-lightgbm/diverse/fold_1.txt), [fold 2](../ml/artifacts/m5-lightgbm/diverse/fold_2.txt), [fold 3](../ml/artifacts/m5-lightgbm/diverse/fold_3.txt) |
| New scored predictions | [predictions.parquet](../ml/artifacts/m5-lightgbm/lightweight/predictions.parquet) | [predictions.parquet](../ml/artifacts/m5-lightgbm/diverse/predictions.parquet) |
| Combined model metrics | [aggregate](../ml/artifacts/m5-lightgbm/lightweight/aggregate_metrics.csv), [fold](../ml/artifacts/m5-lightgbm/lightweight/fold_metrics.csv), [horizon](../ml/artifacts/m5-lightgbm/lightweight/horizon_metrics.csv), [series](../ml/artifacts/m5-lightgbm/lightweight/series_metrics.csv) | [aggregate](../ml/artifacts/m5-lightgbm/diverse/aggregate_metrics.csv), [fold](../ml/artifacts/m5-lightgbm/diverse/fold_metrics.csv), [horizon](../ml/artifacts/m5-lightgbm/diverse/horizon_metrics.csv), [series](../ml/artifacts/m5-lightgbm/diverse/series_metrics.csv) |
| MA(28) comparison | [comparison_to_ma28.csv](../ml/artifacts/m5-lightgbm/lightweight/comparison_to_ma28.csv) | [comparison_to_ma28.csv](../ml/artifacts/m5-lightgbm/diverse/comparison_to_ma28.csv) |
| Gain and split importance | [feature_importance.csv](../ml/artifacts/m5-lightgbm/lightweight/feature_importance.csv) | [feature_importance.csv](../ml/artifacts/m5-lightgbm/diverse/feature_importance.csv) |
| Latest run telemetry | [execution.json](../ml/artifacts/m5-lightgbm/lightweight/execution.json) | [execution.json](../ml/artifacts/m5-lightgbm/diverse/execution.json) |

The first and repeat end-to-end evaluations ran in fresh local macOS ARM64 Python processes. Training times sum the measured calls to native `lightgbm.train` across three folds, excluding example construction. Inference time sums the three initial prediction operations (finite and clipping checks included; no input construction, disk load or application service). The complete elapsed time also includes lineage checks, historical context preparation, native model storage/reload verification, scoring, reports and publication. RSS includes runtime dependencies and histograms in addition to NumPy arrays.

| Measure | Lightweight first | Lightweight repeat | Diverse first | Diverse repeat |
| --- | ---: | ---: | ---: | ---: |
| End-to-end elapsed time | 4.274 s | 4.524 s | 16.347 s | 16.329 s |
| Training time, all 3 fits | 3.109 s | 3.298 s | 13.017 s | 13.050 s |
| Inference, all 3 horizons | 2.392 ms | 3.069 ms | 9.761 ms | 9.860 ms |
| Peak process RSS | 283.30 MiB | 264.88 MiB | 666.78 MiB | 575.92 MiB |
| Total deterministic bytes | 1,664,807 | 1,664,807 | 1,792,702 | 1,792,702 |

Initial training times per lightweight fold were 1.042, 1.073 and 0.994 seconds; per diverse fold, 4.116, 4.343 and 4.558 seconds. The native model files occupy 346,710, 344,222 and 346,553 bytes for lightweight (1,037,485 bytes total), and 366,186, 365,714 and 364,984 bytes for diverse (1,096,884 bytes total). All 14 deterministic files including the native models and manifest reproduced byte-for-byte across each cohort's two executions; variable runtime measurements are separate. These are local research measurements and do not establish production-service latency or full-M5 training resource requirements.

### Verification and Phase 7.3 handoff

All **130 ML tests passed**, including 123 pre-existing regressions and seven new focused direct/horizon, leakage, missing-data, native reload and deterministic integrated experiment tests (`FutureWarning` treated as an error). The synthetic fixtures verify origin-inclusive window calculations, label/date alignment, complete-label horizon sampling, zero and missing observed quantities/prices, category dictionaries and unseen identities, rejection of out-of-origin rows and target-date lag fields, native serialization/reload, nonnegative finite prediction checks, inherited metric consistency and baseline artifact preservation. The integrated test confirms reading history, fitting, predicting and native reload validation occur before loading scoring labels; baseline scoring tables are decoded after all direct forecasts. Adversarial synthetic tests replace future validation sales and price records, recompute the Phase 6 artifact, and verify the training features, labels, vocabularies and prediction matrices remain unchanged. They compare full-artifact filtered inputs against a physically truncated origin-only projection and identical predictions, reject extra target-date features, and ensure every training label lies within the cutoff. The holdout sentinel is never opened.

Independent actual-data checks matched all 379,120 lightweight and 1,895,600 diverse supervised training labels to origin/horizon-indexed history. They matched 6,824,160 lightweight and 34,120,800 diverse origin-derived sales/price feature cells to direct dated-window calculations, checked all training-origin/horizon boundaries, and verified 1,671,300 lightweight plus 8,356,500 diverse existing Phase 6 sales-feature cells against the shared one-step helper after refactoring. For every actual fold, constructing the prediction matrix from the original filtered history and a physically truncated origin-only Parquet copy yielded identical matrices. Reloading all six published native models reproduced the 10,080 LightGBM validation predictions exactly. Original prepared development scoring targets and all metric-table rows matched independent calculations. The earlier baseline files and fingerprints were unchanged. Before and after the diverse and repeat experiment runs, metadata for all 73 original source and earlier-artifact files matched, including the Phase 7.1 experiments; 71 content fingerprints matched, with the two sealed evaluation sources checked by metadata only. Git exclusion, dependency consistency and diff checks passed. Existing PyArrow macOS sandbox hardware-information warnings remain, without affecting the completed checks.

The two cohorts show differing measured benefits from the same direct approach. Historical price availability remains observational and future schedules require explicit origin-time provenance. The direct model estimates expected fulfilled daily unit sales, without establishing unconstrained demand or stock availability. The category vocabularies are cohort-specific; prediction for new goods or stores requires explicit evaluation. Feature importance is a training diagnostic. The fixed stride, configuration, feature list and measured validation results are now recorded for future experiments. Phase 7.3 can build on the same frozen cohort and scoring contract, compare genuine subsequent predictions against the immutable baseline and direct-model metrics, and justify any different strategy or preprocessing using training-contained information. Final model selection, recursive forecasts, hyperparameter tuning, holdout evaluation, production inference and inventory integration remain outside Phase 7.2.


## Phase 7.3 — Direct vs recursive multi-step forecasting

The recursive experiment fits the same fixed LightGBM 4.7.0 CPU regression configuration as Phase 7.2 (seed 42, two threads, 120 rounds, eight-day training-origin stride, no validation-window early stopping). It trains one global one-step model per cohort and fold. At each origin, all series are forecast one calendar day ahead, their own clipped nonnegative fractional expectations are appended to their private histories, and the process repeats for all 28 days. The direct model uses one fixed history snapshot with different horizon and target-date features. The recursive model repeatedly recalculates its history-dependent inputs, so errors can influence later steps.

### Information availability and feature alignment

- For each series, the first candidate training origin is day 28. A one-step example has origin `o` and an observed target at `o+1` no later than the outer training cutoff. Missing next-day labels are skipped. Training windows therefore use more eligible origin dates than the direct model's complete 28-day blocks.
- The ordered 34-feature schema includes five static identifiers (series, item, store, category, department), 21 causal sales statistics, three price features and five deterministic target-date fields. Native categorical vocabularies are fitted only from eligible training identities. Unknown categories use code -1. The recursive model retains the direct model's historical features and adds rolling minima and maxima for 7, 14 and 28 days, while dropping the direct horizon feature. This comparison measures the combined strategy and feature-set choice under the same cohorts, fixed parameters and scoring dates. A later controlled ablation would be needed to isolate the effect of the strategy alone.
- Sales lags 1/7/14/28, rolling means 7/14/28, rolling sample standard deviations 7/28, minima and maxima 7/14/28, zero ratios 7/28, historical recorded-day count, historical zero ratio, days since the most recent positive value and nonzero mean use the shared Phase 6 formulas. The first forecast uses the very same historical origin anchors as training. Later steps apply those formulas to the growing dated series, allowing fractional extrema. Complete rolling windows are required. Missing history stays unknown, expanding ratios exclude missing quantities, and days-since-positive is measured from the last history date. Fractional feedback greater than zero counts as positive, exact zero counts as zero, and each generated value counts as a known buffer day. These later statistics describe model feedback, with weaker information than actual realized sales.
- Prior selling price, its missing indicator and the historical relative price change are frozen at the original origin row (using observed prices strictly before the origin). This deliberately stale snapshot is reused at each recursive step. No target-date realized price, future event/SNAP schedule, precomputed validation lag or realized validation quantity is used. The next date supplies weekday, day of month, month, ISO week and weekend flag.
- The reader projects only historical columns through the fold's origin; exact schema, order, series membership and daily coverage are checked. A copy of each series' original history is used for feedback. Each complete forecast and a native model reload must agree before any scoring labels for that fold are decoded. Frozen earlier predictions are decoded only after the three recursive forecasts have completed. The final evaluation sources remain sealed.

### Actual development benchmark

The three frozen origins are 2016-01-31 (d_1829), 2016-02-28 (d_1857) and 2016-03-27 (d_1885). All six methods use identical keys and labels, with 1,680 lightweight and 8,400 diverse predictions per method. All scoring targets are observed. MAE, RMSE and signed bias are in daily units; WAPE is pooled absolute error divided by total observed units. Positive bias denotes overprediction. All four existing metric tables were recomputed and matched against both immutable prior references.

**Lightweight cohort**

| Method | MAE | RMSE | WAPE | Bias |
|---|---:|---:|---:|---:|
| Naïve | 2.2518 | 4.1126 | 123.26% | +0.7732 |
| Seasonal naïve (7) | 1.9601 | 3.9774 | 107.30% | +0.2351 |
| MA(7) | 1.7281 | 3.3001 | 94.60% | +0.2351 |
| MA(28) | 1.5848 | 2.7782 | 86.75% | +0.0964 |
| Direct LightGBM | 1.7738 | 3.0843 | 97.10% | +0.3017 |
| Recursive LightGBM | 2.0817 | 3.4551 | 113.96% | +1.1399 |

**Diverse cohort**

| Method | MAE | RMSE | WAPE | Bias |
|---|---:|---:|---:|---:|
| Naïve | 1.3288 | 3.0088 | 97.15% | +0.2421 |
| Seasonal naïve (7) | 1.2464 | 2.6231 | 91.12% | -0.0188 |
| MA(7) | 1.0824 | 2.2158 | 79.13% | -0.0188 |
| MA(28) | 1.0446 | 2.0186 | 76.37% | -0.0182 |
| Direct LightGBM | 1.0219 | 1.9050 | 74.71% | -0.0307 |
| Recursive LightGBM | 1.1903 | 2.0939 | 87.02% | +0.3831 |

MA(28) retains the lowest lightweight MAE and RMSE. Direct LightGBM retains the lowest diverse MAE and RMSE. Recursive MAE increases by 17.36% on lightweight and 16.48% on diverse relative to direct. It achieves lower per-series MAE on 2/20 lightweight and 6/100 diverse series, with no ties. The direction and magnitude of the recursive bias suggest positive feedback during the rollout. The smaller cohort is a limited set of food series from one store, while the larger diagnostic cohort broadens representation across the three categories and ten stores. Neither cohort establishes general performance over the M5 population.

### Error behavior across the horizon

Each cell is computed by pooling the underlying observations within the seven-day block. The complete six-model group, fold, series and individual horizon results are preserved in the experiment CSV files.

| Cohort | Days | Direct MAE | Recursive MAE | Direct RMSE | Recursive RMSE | Direct WAPE | Recursive WAPE | Direct bias | Recursive bias |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| lightweight | 1-7 | 1.6910 | 1.6497 | 2.7647 | 2.6007 | 95.59% | 93.25% | +0.3475 | +0.6898 |
| lightweight | 8-14 | 1.8572 | 2.1036 | 3.3191 | 3.5777 | 98.49% | 111.55% | +0.2378 | +1.0183 |
| lightweight | 15-21 | 1.6944 | 2.1755 | 2.8152 | 3.4886 | 105.12% | 134.96% | +0.5188 | +1.5341 |
| lightweight | 22-28 | 1.8524 | 2.3983 | 3.3861 | 4.0021 | 90.78% | 117.54% | +0.1026 | +1.3175 |
| diverse | 1-7 | 0.9997 | 1.0830 | 1.9509 | 2.0184 | 73.15% | 79.24% | -0.0186 | +0.1460 |
| diverse | 8-14 | 1.0349 | 1.1807 | 1.7966 | 1.9520 | 74.94% | 85.50% | -0.0197 | +0.3637 |
| diverse | 15-21 | 1.0357 | 1.2635 | 1.9511 | 2.2508 | 77.16% | 94.12% | -0.0085 | +0.4710 |
| diverse | 22-28 | 1.0174 | 1.2342 | 1.9169 | 2.1417 | 73.65% | 89.34% | -0.0759 | +0.5516 |


Lightweight recursive MAE starts slightly below direct in days 1–7, then increases from 1.6497 to 2.3983. The gap widens from −0.0414 to +0.5459 units/day. Diverse recursive MAE rises from 1.0830 to 1.2635 in days 15–21 and eases to 1.2342 in days 22–28, while bias rises across all four groups. These measurements are consistent with compounding errors, with a nonmonotonic trajectory on diverse. Expected-value feedback replaces intermittent realized zeros and spikes with smooth fractional values, which can change the distribution of later input features. Changing scoring-date sales patterns, the extra extrema features and the different number of supervised examples also affect the observed gaps.

| Cohort | Fold | Direct MAE | Recursive MAE | Direct RMSE | Recursive RMSE | Direct WAPE | Recursive WAPE | Direct bias | Recursive bias |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| lightweight | fold_1 | 1.8816 | 2.5254 | 3.2382 | 4.3045 | 103.81% | 139.33% | +0.2066 | +1.4142 |
| lightweight | fold_2 | 1.8049 | 1.8104 | 3.2075 | 2.8407 | 92.82% | 93.10% | +0.2341 | +0.7971 |
| lightweight | fold_3 | 1.6347 | 1.9094 | 2.7863 | 3.0355 | 94.87% | 110.81% | +0.4644 | +1.2085 |
| diverse | fold_1 | 1.0132 | 1.1870 | 1.9443 | 2.0675 | 75.61% | 88.58% | -0.0258 | +0.3929 |
| diverse | fold_2 | 1.0179 | 1.1351 | 1.8991 | 1.8755 | 72.04% | 80.34% | -0.0912 | +0.2757 |
| diverse | fold_3 | 1.0347 | 1.2488 | 1.8708 | 2.3153 | 76.60% | 92.46% | +0.0250 | +0.4806 |


The recursive RMSE is lower in fold 2 for both cohorts, although its MAE is higher in every fold. Each cohort's per-series table includes all series, including all-zero scoring histories where WAPE is undefined. The chart selection retains the baseline rule based on first-fold history zero proportions, with the least and most zero-heavy series plotted for all three folds. The additional figures compare pooled MAE and RMSE, individual step error trajectories and all series' MAE differences in identifier order.

### Reproduce and inspect the experiments

From the repository root with the existing pinned ML environment and frozen Phase 6.6, 7.1 and 7.2 outputs available, run:

```bash
ml/.venv/bin/python -m ml.m5.recursive_evaluation --cohort lightweight
ml/.venv/bin/python -m ml.m5.recursive_evaluation --cohort diverse
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

Each ignored `ml/artifacts/m5-lightgbm-recursive/<cohort>/` contains `fold_1.txt` through `fold_3.txt`, native tree importance, `predictions.parquet`, `aggregate_metrics.csv`, `fold_metrics.csv`, `series_metrics.csv`, `horizon_metrics.csv`, `horizon_group_metrics.csv` and `strategy_comparison.csv`. Charts are `strategy-errors.png`, `horizon-mae.png`, `horizon-rmse.png`, `series-mae-difference.png`, `least-zero-heavy.png` and `most-zero-heavy.png`. The manifest binds both earlier experiment hashes, the frozen input fingerprints, fold identifiers, label cutoffs, fitted category vocabularies, configuration, ordered feature contract and artifact SHA-256 checksums. The separate execution file records measured build, training and rollout timings and process peak RSS. The runner rejects output directories overlapping the frozen references or input data. Repeated commands confirm deterministic bytes and refresh variable telemetry.

### Resource measurements and verification

Both runs used the pinned macOS ARM64 ML environment with no dependency changes. Timings below are sums over the three folds except for total wall time and process peak RSS. Rollout time includes feature recalculation and native prediction for each of the 28 steps. Total wall time also includes lineage verification, building training examples, native serialization and reload rollouts, scoring and rendering. Resource measurements are local and vary between runs.

| Measurement | Lightweight first | Lightweight repeat | Diverse first | Diverse repeat |
|---|---:|---:|---:|---:|
| Training examples (fold 1/2/3) | 4,520 / 4,580 / 4,660 | same | 22,600 / 22,900 / 23,300 | same |
| Total training examples | 13,760 | 13,760 | 68,800 | 68,800 |
| Training time (s) | 0.221 | 0.211 | 0.616 | 0.608 |
| Inference time (s) | 5.010 | 4.974 | 24.545 | 25.389 |
| Total wall time (s) | 11.634 | 11.371 | 53.531 | 54.733 |
| Peak process RSS (MiB) | 259.45 | 258.59 | 383.83 | 387.39 |
| Three native model files (bytes) | 454,333 | 454,333 | 634,031 | 634,031 |
| Predictions Parquet (bytes) | 18,355 | 18,355 | 67,186 | 67,186 |
| Deterministic output including manifest (bytes) | 1,445,293 | 1,445,293 | 1,875,459 | 1,875,459 |

Including variable execution telemetry, repeat directories contained 1,446,217 and 1,876,378 bytes respectively. All six native models reloaded with identical predictions. Each cohort reproduced all 17 deterministic artifacts and its manifest byte-for-byte. Zero negative predictions required clipping on either actual cohort. The latest training label days were d_1829, d_1853 and d_1885, inside the respective fold cutoffs. Recursive training used substantially fewer examples and lower peak RSS than the Phase 7.2 direct run. Recursive inference took substantially longer because the implementation deliberately reuses the validated full-history pandas feature formulas for each successive day. The code batches all series into one LightGBM prediction call per day, with linear-sized independent histories. Larger cohorts may justify a separately tested incremental statistics implementation.

The full suite passed with 136 tests (six new recursive regressions) in 11.33 seconds using FutureWarning as error. Tests exercised all 28 steps, fractional extrema, intermittent/missing/all-zero history, unseen categories, cutoff and label alignment, future sales/price/calendar perturbation, physically truncated history, prior-prediction feedback, guarded holdout access, native reload, deterministic output and original metric consistency. Additional actual-data checks verified 82,560 training labels against historical quantities, 1,073,280 lag/mean/min/max feature cells against independent dated-window calculations, 10,080 scored quantities against the frozen prepared development data and every published deterministic artifact checksum. Metadata for all 106 original source, report and earlier experiment files remained unchanged. Content fingerprints were checked for 103 of these, with the sealed raw evaluation CSV, prepared holdout Parquet and sample submission checked only by file metadata. Git exclusions and dependency consistency passed. PyArrow reported the existing sandbox-restricted macOS hardware-information warnings during execution; pip reported the existing inaccessible cache directory. Both experiments and dependency verification completed successfully.

### Limitations and Phase 7.4 handoff

The models forecast observed sales. Selling prices are observational and are distinct from inventory costs, while zero sales cannot establish a stockout. Neither cohort proves population-wide model superiority. Both strategies use fixed settings and small development cohorts. The recursive model's predicted history alters the distribution of its later features, and frozen prices may be stale. The measured direct/recursive difference also includes unequal training example counts and the six additional extrema features. The next model-comparison phase can use the six-model score tables, consistent forecast keys, horizon and series breakdowns, and resource costs to specify a selection protocol before opening the final holdout. Compare the simple MA(28) benchmark as well as the fitted models and consider performance across origins and intermittent series. Any new tuning or feature ablation must use chronological training-contained validation. Final model selection, hyperparameter tuning, final holdout evaluation, production integration and inventory recommendations remain deferred.

## Phase 7.4 — Comprehensive forecast comparison and backtesting audit

The comparison reuses all six frozen methods, model version 1, on the original three development origins (2016-01-31, 2016-02-28 and 2016-03-27). No frozen model was retrained or overwritten. Each model has 1,680 lightweight or 8,400 diverse scoring targets, with exact series identifiers, dates, horizon steps, fold origins and observed sales. The runner verifies pinned pipeline and experiment manifests, every deterministic input artifact checksum, cohort selection and fold configuration. It reads separate normalized development labels for each scoring window and validates each model against those labels. It recomputes all previously saved aggregate/fold/series/horizon tables, including the Phase 7.3 horizon groups, before producing diagnostics. Cohorts remain entirely separate, including in paired intervals.

### Rankings

MAE and RMSE are in daily units. WAPE is the pooled absolute error divided by total actual units, shown as a percentage. Bias is prediction minus actual, with positive values denoting overprediction. MAE, RMSE and WAPE receive independent ascending ranks (minimum rank for ties). WAPE has the same ordering as MAE within a common nonzero-total scoring group. Zero-total groups retain absolute errors and have undefined WAPE. Signed bias is retained without a numeric rank.

| Cohort | Method | MAE rank | RMSE rank | MAE | RMSE | WAPE | Bias |
|---|---|---:|---:|---:|---:|---:|---:|
| lightweight | MA(28) | 1 | 1 | 1.5848 | 2.7782 | 86.75% | +0.0964 |
| lightweight | MA(7) | 2 | 3 | 1.7281 | 3.3001 | 94.60% | +0.2351 |
| lightweight | Direct | 3 | 2 | 1.7738 | 3.0843 | 97.10% | +0.3017 |
| lightweight | Seasonal naïve | 4 | 5 | 1.9601 | 3.9774 | 107.30% | +0.2351 |
| lightweight | Recursive | 5 | 4 | 2.0817 | 3.4551 | 113.96% | +1.1399 |
| lightweight | Naïve | 6 | 6 | 2.2518 | 4.1126 | 123.26% | +0.7732 |
| diverse | Direct | 1 | 1 | 1.0219 | 1.9050 | 74.71% | -0.0307 |
| diverse | MA(28) | 2 | 2 | 1.0446 | 2.0186 | 76.37% | -0.0182 |
| diverse | MA(7) | 3 | 4 | 1.0824 | 2.2158 | 79.13% | -0.0188 |
| diverse | Recursive | 4 | 3 | 1.1903 | 2.0939 | 87.02% | +0.3831 |
| diverse | Seasonal naïve | 5 | 5 | 1.2464 | 2.6231 | 91.12% | -0.0188 |
| diverse | Naïve | 6 | 6 | 1.3288 | 3.0088 | 97.15% | +0.2421 |


| Cohort | Origin | MAE ranking (ascending) | Lowest MAE |
|---|---|---|---:|
| lightweight | 2016-01-31 | MA(28) → Direct → MA(7) → Seasonal naïve → Recursive → Naïve | 1.8307 |
| lightweight | 2016-02-28 | MA(7) → MA(28) → Seasonal naïve → Direct → Recursive → Naïve | 1.4819 |
| lightweight | 2016-03-27 | MA(28) → MA(7) → Direct → Seasonal naïve → Naïve → Recursive | 1.3761 |
| diverse | 2016-01-31 | Direct → MA(28) → MA(7) → Recursive → Seasonal naïve → Naïve | 1.0132 |
| diverse | 2016-02-28 | Direct → MA(28) → MA(7) → Recursive → Naïve → Seasonal naïve | 1.0179 |
| diverse | 2016-03-27 | Direct → MA(28) → MA(7) → Recursive → Seasonal naïve → Naïve | 1.0347 |


MA(28) wins lightweight folds 1 and 3, with MA(7) winning fold 2. Direct wins all three diverse folds on MAE, but its fold 1 margin over MA(28) is only 0.00018 units/day. The diverse pooled direct MAE reduction is 2.17% relative to MA(28). The lightweight direct MAE is 11.93% higher. The complete rank tables include all six models' MAE, RMSE, WAPE and bias for all folds.

### Horizon-wise results

The four seven-day groups pool underlying forecast/target pairs. Individual steps 1–28 are also retained with all four measures.

| Cohort | Days | Naïve MAE | Seasonal naïve | MA(7) | MA(28) | Direct | Recursive |
|---|---|---:|---:|---:|---:|---:|---:|
| lightweight | 1-7 | 1.9452 | 1.8738 | 1.4963 | 1.5499 | 1.6910 | 1.6497 |
| lightweight | 8-14 | 2.3048 | 2.1524 | 1.8293 | 1.6380 | 1.8572 | 2.1036 |
| lightweight | 15-21 | 2.3500 | 1.8119 | 1.7167 | 1.4953 | 1.6944 | 2.1755 |
| lightweight | 22-28 | 2.4071 | 2.0024 | 1.8704 | 1.6559 | 1.8524 | 2.3983 |
| diverse | 1-7 | 1.2871 | 1.2214 | 1.0629 | 1.0337 | 0.9997 | 1.0830 |
| diverse | 8-14 | 1.3433 | 1.2681 | 1.0673 | 1.0277 | 1.0349 | 1.1807 |
| diverse | 15-21 | 1.3533 | 1.2486 | 1.1152 | 1.0564 | 1.0357 | 1.2635 |
| diverse | 22-28 | 1.3314 | 1.2476 | 1.0844 | 1.0606 | 1.0174 | 1.2342 |


MA(28) is relatively stable across these groups (lightweight 1.4953–1.6559, diverse 1.0277–1.0606). MA(7) wins lightweight days 1–7, MA(28) wins the remaining three groups. Direct leads three diverse groups, with MA(28) ahead in days 8–14. Recursive lightweight MAE increases from 1.6497 to 2.3983 and diverse MAE rises through days 15–21 before easing to 1.2342. The direct model's error varies by horizon without the same sustained increase in bias. Recursive diverse bias rises from +0.1460 to +0.5516, while direct bias remains within −0.0759 to −0.0085. Feedback, forecast-target distributions and differences in training design may all contribute to these patterns.

### Series-level and paired diagnostics

For every series the comparison reports all model metrics and ranks, all three individual fold errors, the count of folds with positive or negative bias, and a high-error flag for MAE at or above the model's own series 90th percentile. All 15 model pairs have aggregate, per-fold and per-series error differences. Candidate minus reference MAE below zero favors the candidate. Relative change divides by the reference MAE where positive. A per-series absolute delta within 1e-12 counts as a tie. The per-target signed difference in absolute errors is also summarized by quantiles.

| Cohort | Candidate vs reference | MAE difference | Relative change | Series W/L/T | Descriptive 95% interval |
|---|---|---:|---:|---:|---:|
| lightweight | Direct vs MA(28) | +0.1890 | +11.93% | 12/8/0 | [-0.0965, +0.7003] |
| lightweight | Recursive vs MA(28) | +0.4970 | +31.36% | 1/19/0 | [+0.1374, +0.9418] |
| lightweight | Recursive vs Direct | +0.3080 | +17.36% | 2/18/0 | [+0.0289, +0.6302] |
| diverse | Direct vs MA(28) | -0.0227 | -2.17% | 55/45/0 | [-0.0540, +0.0027] |
| diverse | Recursive vs MA(28) | +0.1457 | +13.95% | 14/86/0 | [+0.0985, +0.1955] |
| diverse | Recursive vs Direct | +0.1684 | +16.48% | 6/94/0 | [+0.1166, +0.2238] |


The descriptive interval uses 2,000 deterministic item-cluster resamples (seed 42). Each sampled item includes all of its store-series and all three complete fold histories of scoring errors. Resamples pool error sums and observation counts. There are 20 item clusters in lightweight and 99 in diverse. This preserves within-series and repeated-item dependence across the origins. Shared store shocks, seasonality and the small non-random cohorts constrain interpretation. The ranges are conditional on the observed folds and cannot establish statistical significance or population-wide superiority. Direct versus MA(28) includes zero in both ranges.

Direct improves on MA(28) in 12 of 20 lightweight series despite a higher pooled MAE. The complete ordered pair table shows its largest lightweight regression (+4.7665 units/day, FOODS_1_004_CA_1) and improvement (−0.4703, FOODS_1_018_CA_1). On diverse, direct wins 55/100 against MA(28). Its largest improvement is −0.8370 (FOODS_1_099_CA_1) and its largest regression is +0.3063 (FOODS_3_329_TX_2). Recursive consistently overpredicts across all three folds for 16/20 lightweight and 59/100 diverse series. Direct does so for 4/20 and 15/100, and consistently underpredicts 1/20 and 15/100. Two diverse series have zero total evaluation sales and hence undefined per-series WAPE for all six models. Every series contributes its absolute and squared errors.

| Model | Lightweight series with lowest MAE | Diverse series with lowest MAE |
|---|---:|---:|
| Naïve | 4 | 42 |
| Seasonal naïve | 1 | 12 |
| MA(7) | 2 | 16 |
| MA(28) | 5 | 18 |
| Direct | 9 | 21 |
| Recursive | 1 | 4 |


Tied minimum MAE counts for all tied models, so totals can exceed cohort sizes. The naïve method wins or ties many diverse series, despite its highest pooled MAE. This reinforces the importance of retaining all baselines and inspecting error magnitudes.

### Historical intermittency and metadata

Origin-time diagnostics use only history through each fold cutoff. Rows report observed, missing and positive days, zero ratio, observed-day average interval (observed days divided by positive days, undefined when no positive day exists), mean volume, sample standard deviations of observed and positive sales and positive frequency. Groups are insufficient history (<28 observed dates), all-zero (at least 28 observed and zero positive dates), low-zero (<25%), medium-zero (25–<75%) and high-zero (75–<100%). Unknown values are excluded from ratios and never filled with zeros. Groups are recomputed independently at each fold.

| Cohort | Zero-sales group | Distinct series | Series-folds | MA(28) MAE | Direct MAE | Recursive MAE | Lowest MAE model |
|---|---|---:|---:|---:|---:|---:|---|
| lightweight | high_zero | 3 | 9 | 0.5360 | 0.5173 | 0.7560 | MA(7) |
| lightweight | low_zero | 1 | 3 | 5.6097 | 5.1394 | 5.7657 | Direct |
| lightweight | medium_zero | 16 | 48 | 1.5299 | 1.7990 | 2.1001 | MA(28) |
| diverse | high_zero | 50 | 150 | 0.5154 | 0.5050 | 0.6563 | MA(7) |
| diverse | low_zero | 1 | 1 | 0.0000 | 0.3187 | 1.3083 | MA(28), MA(7), Naïve, Seasonal naïve |
| diverse | medium_zero | 50 | 149 | 1.5844 | 1.5471 | 1.7272 | Direct |


No groups are all-zero or insufficient at their origin in these cohorts. One diverse low-zero instance subsequently has no sales over its scoring dates, producing a four-baseline tie at zero error. It remains a one-series-fold observation, with no stockout inference. On the diverse high-zero group, MA(7) leads, followed by direct, while recursive has higher MAE and positive bias (+0.2386). Direct leads the 149 medium-zero series-folds. The lightweight low-zero category contains just one series, and MA(28) leads its medium-zero group. The 20-series cohort is confined to FOODS_1 in CA_1, precluding cross-store or cross-category conclusions.

The diverse cohort covers 34 FOODS, 33 HOBBIES and 33 HOUSEHOLD series (102/99/99 series-folds). Direct has the lowest MAE in FOODS (1.3520) and HOUSEHOLD (0.8883), and MA(7) in HOBBIES (0.7995). Across ten stores of ten series each, direct leads four, MA(28) three, MA(7) two and naïve one. Across seven departments, direct leads all three FOODS departments, MA(7) two, MA(28) two. Complete group tables contain all model measures and distinct series/series-fold/scoring-row counts for each store, category and department. Subgroup comparisons are descriptive and do not generalize across the full M5 dataset.

### Fairness audit and matched supplemental experiment

| Contract | Frozen direct | Frozen recursive |
|---|---|---|
| Ordered features | 29 (28 shared plus horizon step) | 34 (28 shared plus 6 rolling extrema) |
| Eligible origin stride | 8 days, first origin day 28, full 28 observed labels through cutoff | 8 days, first origin day 28, one observed next-day label through cutoff |
| Lightweight training examples by fold | 124,320 / 126,560 / 128,240 | 4,520 / 4,580 / 4,660 |
| Diverse training examples by fold | 621,600 / 632,800 / 641,200 | 22,600 / 22,900 / 23,300 |
| Objective | Regression over all 28 target-step labels | Next-day regression with iterative expected-value feedback |
| Model configuration | 120 rounds, seed 42, two threads, learning rate 0.05, leaves 31, depth 6, minimum leaf data 100, L2 1, max bin 63 | Same frozen settings |
| Missing values and identities | Native NaN, training-only sorted categorical codes, unseen -1 | Same |
| Origin information | Deterministic target calendar and horizon, fixed origin history and prices | Same deterministic dates and frozen price snapshot, updated lag/rolling/intermittency features from own predictions |
| Forecast coverage | 28 steps from a single batch | 28 sequential batches |

This frozen benchmark compares complete forecasting pipelines. The supplemental lightweight diagnostic matches the existing direct model's 28 shared covariates, full-block eligible origins, stride, category vocabulary, fixed parameters and date alignment. The code reconstructs all direct training examples and confirms each matched recursive feature row and label equals the direct first-horizon row. The frozen direct model remains the reference. The matched model learns from 4,440 / 4,520 / 4,580 origins (13,540 one-day targets) and the direct model uses 28 labels per each of those origins (379,120 labels). Both use deterministic future calendar fields. Removing extrema and limiting recursive training origins narrows the design difference, with the intrinsic target formulation and feedback still differing. Exact target-count matching would change one or both learning objectives.

| Lightweight strategy | MAE | RMSE | WAPE | Bias |
|---|---:|---:|---:|---:|
| Frozen direct | 1.7738 | 3.0843 | 97.10% | +0.3017 |
| Frozen recursive | 2.0817 | 3.4551 | 113.96% | +1.1399 |
| Matched recursive | 2.0104 | 3.4204 | 110.05% | +0.9363 |

Matched recursive MAE is lower than the original recursive MAE, but remains 13.34% above direct. Its group MAE values are 1.6526, 2.0690, 2.0575 and 2.2625 and its bias is positive in each group. Both matched changes are applied together, so their individual effects are unresolved. The diagnostic enables a stronger strategy comparison without claiming causation. Three separately stored native models reproduce their 1,680 predictions exactly after reload. The diverse frozen benchmark is unchanged and the matched diagnostic is limited to lightweight.

### Computational costs and practical value

The following telemetry originates from the verified prior experiments' last execution records. Baseline elapsed time includes all four methods, verification and reporting, and no isolated per-model inference timing was recorded. Direct inference excludes input matrix construction. Recursive inference includes repeated feedback feature calculations. Times are local to the small cohorts; peak RSS includes each full process.

| Cohort | Method | Total seconds | Training seconds | Inference seconds | Peak RSS MiB | Native model bytes |
|---|---|---:|---:|---:|---:|---:|
| lightweight | Four baselines combined | 0.793 | No fit | Unmeasured | 184.16 | 0 |
| lightweight | Direct | 4.524 | 3.298 | 0.003069 | 264.88 | 1,037,485 |
| lightweight | Recursive | 11.371 | 0.211 | 4.974368 | 258.59 | 454,333 |
| diverse | Four baselines combined | 1.794 | No fit | Unmeasured | 233.06 | 0 |
| diverse | Direct | 16.329 | 13.050 | 0.009860 | 575.92 | 1,096,884 |
| diverse | Recursive | 54.733 | 0.608 | 25.389114 | 387.39 | 634,031 |


Both fitted methods introduce the same three training-related packages relative to the original research environment (LightGBM, SciPy and Narwhals). The four baselines need no fitted native model or additional training dependency. MA(28) needs only a complete trailing window, whereas direct requires a trained model and validated feature/categorical contract per cohort/fold. Recursive has a smaller native model and faster fitting here, but repeated feature calculation makes rollout much slower and adds state-management complexity. All six cover 28 horizons. The diverse direct improvement over MA(28) is modest relative to the extra operational cost, and the lightweight result favors the baseline. The error-versus-inference figure displays only measured fitted-model inference; scope differences are recorded in telemetry. No full-population runtime estimate is supported.

### Reproduction and artifacts

```bash
ml/.venv/bin/python -m ml.m5.model_comparison --cohort lightweight --matched
ml/.venv/bin/python -m ml.m5.model_comparison --cohort diverse
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

The standalone analysis workflow loads the exact existing bundles and experiment references. It supports paths for byte-identical copies with `--bundle-dir`, `--baseline-dir`, `--direct-dir`, `--recursive-dir` and a separate `--output-dir`. Default output is `ml/artifacts/m5-model-comparison/lightweight-matched/` with a separate `matched-lightgbm/` subdirectory, and `ml/artifacts/m5-model-comparison/diverse/`. Without `--matched` the lightweight comparison alone writes to `lightweight/`. Each directory contains a generated `report.md`, full diagnostic CSVs, eight deterministic figures (overall, fold, horizon, strategy, wins, intermittency, signed bias and paired distributions) and a pinned manifest. The source resource rows, inference-cost plot and variable local telemetry are separate from the deterministic manifest, with the variable chart checksum recorded in execution.json. The supplemental directory contains native text models, predictions and metric tables. Repeated runs recreate and verify the full deterministic output before publishing only variable timing updates.

| Measurement | Lightweight with matched first | Lightweight repeat | Diverse first | Diverse repeat |
|---|---:|---:|---:|---:|
| Wall time (s) | 12.628 | 12.486 | 3.045 | 2.990 |
| Peak RSS (MiB) | 332.23 | 332.14 | 341.91 | 337.88 |
| Deterministic output bytes including manifest | 1,376,447 | 1,376,447 | 1,532,159 | 1,532,159 |
| Deterministic artifacts excluding manifest | 36 | 36 | 27 | 27 |

Repeat directory sizes including variable files were 1,423,082 and 1,578,935 bytes. Matched model training/inference totals were 0.199/5.107 seconds on the first run and 0.188/5.067 seconds on repeat. Its three native model files totaled 468,021 bytes. Both comparison bundles reproduced all deterministic artifact bytes. Representative figures were visually reviewed.

The complete ML suite passed (142 tests, six new comparison regressions) in 14.93 seconds, with FutureWarning promoted to error. Tests cover incompatible or duplicate forecast keys, cohort/target/manifest rejection, missing and zero history, rank and pooled metric semantics, horizon grouping, paired resampling, matched feature/label alignment, guarded holdout access and deterministic experiment repetition. Verified all 144 original research files by metadata, with 141 content fingerprints unchanged; the raw evaluation CSV, prepared holdout and sample submission were checked by metadata only. No new dependencies, Git-tracked datasets, generated research artifacts or credentials were introduced. Dependency consistency and Git diff checks passed. Existing sandbox macOS PyArrow hardware-information and pip cache warnings were observed, without blocking the runs.

### Phase 7.5 handoff

Retain MA(28) as the primary simple benchmark, MA(7) as a strong short-horizon/high-zero comparator, and prioritize direct LightGBM for bounded chronological hyperparameter optimization. The diverse gain is small, the paired range includes zero and lightweight performance is worse than MA(28), so a robust optimization protocol should retain both cohorts, preserve identical keys and evaluate per-series and bias as well as pooled MAE/RMSE. Recursive is a secondary candidate for a limited diagnostic focused on feedback stability and intermittent sales, given its larger bias, weaker MAE and slower inference in both cohorts. Any tuning must use training-contained temporal validation and an explicitly frozen selection criterion; the existing development-fold metrics have already been consulted. A controlled experiment with aligned objectives or additional independent development origins may clarify the source of the differences. Final model selection and holdout access remain deferred. The research models estimate observed sales, and stock availability, unmet demand and inventory optimization require additional operational information.

## Phase 7.5 — LightGBM hyperparameter optimization and experiment tracking

The bounded experiment optimizes the global direct multi-horizon LightGBM model using the existing pinned LightGBM 4.7.0 research environment. The 100-series diverse cohort alone supplies the optimization objective. The 20-series lightweight cohort is evaluated after the selected configuration is locked, with no retuning on its scores. The two cohorts have zero overlapping product/store series and one shared item identifier at different stores. Common calendar periods, the shared data source and earlier development analyses remain sources of dependence, so lightweight is a robustness diagnostic with limited independence.

### Search design and information boundaries

The search fixes the original regression objective, 29-feature schema, historical-only price inputs, training-only categorical vocabulary, deterministic target calendar, eight-day training-origin stride, 28-day horizon and three expanding-window origins (2016-01-31, 2016-02-28 and 2016-03-27). The actual next 28 historical quantities for each training block must end at or before the fold origin. Validation inputs are formed entirely from confirmed origin history and deterministic horizon/date fields. Each native model is saved and reloaded to reproduce all 28 predictions before its validation labels are decoded. There is no scored-window early stopping or validation feedback. The prepared development labels are checked independently by cohort, series, date, origin, fold and horizon step.

A seeded discrete random search uses seed 42 with the frozen control first, rejecting repeated configurations and combinations whose leaves exceed $2^{depth}$. The default budget is 18 configurations including control, with a configurable budget of 1–256 for distinct experiment directories. The model seed remains 42, the default thread count is two, maximum bin is 63, deterministic CPU column-wise training is retained and bagging is disabled. Parameters vary jointly within the following conservative choices.

| Parameter | Discrete choices |
|---|---|
| learning_rate | 0.025, 0.04, 0.05, 0.075 |
| num_leaves | 15, 23, 31, 47 |
| max_depth | 4, 6, 8 |
| min_data_in_leaf | 100, 250, 500 |
| num_boost_round (boosting_rounds) | 80, 120, 160 |
| feature_fraction | 0.8, 0.9, 1.0 |
| lambda_l1 | 0, 0.1, 1 |
| lambda_l2 | 0.5, 1, 3, 10 |

These choices limit model capacity, vary shrinkage and regularization and allow feature subsampling while holding the feature contract fixed. Each configuration has a stable SHA-derived trial ID. The plan, ordered candidates and source fingerprints are fixed before any fitting. Selection minimizes pooled diverse development MAE across all 8,400 scored observations. Exact ties use ascending trial ID. RMSE, WAPE and signed bias are descriptive companion metrics. The search does not change the criterion after viewing results.

The runner uses a single exclusive file lock and one isolated worker process at a time. Each worker fits folds sequentially, records its own peak RSS and stages native models, predictions, metrics and checksums. Completed directories are atomically published only after verification. The search rejects incompatible input manifests, unexpected trial IDs, corrupt deterministic artifacts and changed search configurations. Failed trials have explicit immutable failure records and are excluded from ranking; resuming skips those recorded failures. Interrupted unpublished work can be retried on resume. The selected configuration is locked before lightweight labels are read. Variable timing and session records are excluded from deterministic artifact checksums. The original baseline and direct references are verified against both cohort manifests and prior metric tables.

### Actual trial results

All 18 candidate configurations completed all three diverse folds, with zero failed or skipped trials during the initial execution. The control reproduced the original 8,400 diverse direct predictions exactly. Every candidate retained 621,600 / 632,800 / 641,200 training examples per fold (1,895,600 per candidate). The lightweight diagnostic retained 124,320 / 126,560 / 128,240 examples. All 54 search models and three diagnostic models reproduced their predictions after native reload. There were zero negative predictions requiring clipping and all 152,880 forecast records (151,200 repeated-search predictions and 1,680 diagnostic predictions) were finite and nonnegative. These repeated trial records reuse the same validation targets.

| Trial | Rate | Leaves | Depth | Min leaf | Rounds | Feature fraction | L1 | L2 | MAE | RMSE | WAPE | Bias |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 (control) | 0.05 | 31 | 6 | 100 | 120 | 1 | 0 | 1 | 1.0219 | 1.9050 | 74.71% | -0.0307 |
| 2 | 0.025 | 15 | 8 | 250 | 80 | 0.8 | 0 | 0.5 | 1.0521 | 1.9697 | 76.92% | -0.1314 |
| 3 | 0.075 | 31 | 6 | 100 | 80 | 0.9 | 0 | 0.5 | 1.0212 | 1.9127 | 74.66% | -0.0325 |
| 4 | 0.075 | 15 | 6 | 250 | 160 | 0.9 | 0 | 10 | 1.0220 | 1.8975 | 74.71% | -0.0182 |
| 5 | 0.04 | 15 | 4 | 500 | 80 | 0.9 | 0 | 1 | 1.0279 | 1.9157 | 75.15% | -0.0791 |
| 6 | 0.025 | 47 | 6 | 250 | 160 | 0.9 | 0 | 3 | 1.0242 | 1.9041 | 74.88% | -0.0419 |
| 7 | 0.05 | 23 | 8 | 250 | 160 | 1 | 1 | 0.5 | 1.0233 | 1.9145 | 74.81% | -0.0273 |
| 8 | 0.05 | 15 | 4 | 100 | 120 | 0.9 | 0.1 | 0.5 | 1.0192 | 1.9035 | 74.51% | -0.0551 |
| 9 | 0.075 | 47 | 6 | 100 | 80 | 1 | 0.1 | 0.5 | 1.0211 | 1.9134 | 74.65% | -0.0433 |
| 10 | 0.025 | 15 | 4 | 500 | 80 | 1 | 0.1 | 0.5 | 1.0566 | 1.9751 | 77.24% | -0.1233 |
| 11 | 0.075 | 47 | 8 | 250 | 160 | 0.9 | 1 | 0.5 | 1.0304 | 1.9373 | 75.33% | -0.0078 |
| 12 | 0.025 | 31 | 8 | 250 | 80 | 0.9 | 0.1 | 1 | 1.0509 | 1.9613 | 76.83% | -0.1215 |
| 13 (selected) | 0.075 | 15 | 8 | 500 | 120 | 1 | 0 | 0.5 | 1.0128 | 1.8827 | 74.04% | -0.0248 |
| 14 | 0.04 | 15 | 4 | 500 | 120 | 0.8 | 1 | 1 | 1.0178 | 1.8968 | 74.41% | -0.0647 |
| 15 | 0.04 | 47 | 8 | 100 | 120 | 1 | 1 | 10 | 1.0197 | 1.9121 | 74.55% | -0.0559 |
| 16 | 0.04 | 23 | 8 | 250 | 120 | 1 | 1 | 3 | 1.0228 | 1.9097 | 74.77% | -0.0523 |
| 17 | 0.025 | 15 | 6 | 100 | 160 | 0.8 | 0.1 | 10 | 1.0207 | 1.9058 | 74.62% | -0.0710 |
| 18 | 0.04 | 23 | 8 | 500 | 160 | 0.9 | 0 | 10 | 1.0172 | 1.8946 | 74.36% | -0.0405 |


Trial 13 (`trial-03548e5e8132220b`) is the locked development-search candidate. It uses learning rate 0.075, 15 leaves, depth 8, minimum leaf size 500, 120 boosting rounds, feature fraction 1, L1 0 and L2 0.5. Its pooled diverse MAE is 1.0127814314. Eight candidates improve upon the control's MAE, and nine have worse MAE. The lowest and highest search MAEs are 1.0128 and 1.0566. Joint parameter variation prevents attributing improvement to an individual hyperparameter. The selected configuration has 5,395 leaves across three models versus 11,134 for control, and 578,517 native model bytes versus 1,096,884, reductions of 51.54% and 47.26% respectively. Candidates with 47 leaves and 160 rounds had greater fitting costs and weaker development MAE than the selected configuration. Very small learning rates with 80 rounds also had worse errors. These results describe capacity and development performance; without independent tuning validation or training-error comparisons, they do not establish overfitting or isolate parameter effects.

### Frozen benchmark comparison and lightweight diagnostic

| Cohort | Method | MAE | RMSE | WAPE | Signed bias |
|---|---|---:|---:|---:|---:|
| diverse | Frozen direct | 1.0219 | 1.9050 | 74.71% | -0.0307 |
| diverse | Trial 13 | 1.0128 | 1.8827 | 74.04% | -0.0248 |
| diverse | MA(28) | 1.0446 | 2.0186 | 76.37% | -0.0182 |
| diverse | MA(7) | 1.0824 | 2.2158 | 79.13% | -0.0188 |
| lightweight | Frozen direct | 1.7738 | 3.0843 | 97.10% | +0.3017 |
| lightweight | Trial 13 | 1.7297 | 2.9876 | 94.69% | +0.2944 |
| lightweight | MA(28) | 1.5848 | 2.7782 | 86.75% | +0.0964 |
| lightweight | MA(7) | 1.7281 | 3.3001 | 94.60% | +0.2351 |


| Cohort | Reference | Candidate minus reference MAE | Relative MAE change | RMSE change | WAPE change (percentage points) | Bias change |
|---|---|---:|---:|---:|---:|---:|
| diverse | MA(7) | -0.0697 | -6.44% | -0.3332 | -5.09 | -0.0060 |
| diverse | MA(28) | -0.0318 | -3.05% | -0.1359 | -2.33 | -0.0066 |
| diverse | Frozen direct | -0.0091 | -0.89% | -0.0223 | -0.67 | +0.0059 |
| lightweight | MA(7) | +0.0015 | +0.09% | -0.3126 | +0.08 | +0.0592 |
| lightweight | MA(28) | +0.1449 | +9.14% | +0.2094 | +7.93 | +0.1979 |
| lightweight | Frozen direct | -0.0441 | -2.48% | -0.0967 | -2.41 | -0.0073 |


The diverse candidate reduces searched-fold MAE by 0.89% relative to the original direct model and 3.05% versus MA(28), with better RMSE and WAPE as well. It has a small negative bias of −0.0248 units/day. The locked lightweight diagnostic improves on frozen direct MAE by 2.48%, but its MAE remains 9.14% higher than MA(28) and 0.09% higher than MA(7). Its lighter bias reduction from +0.3017 to +0.2944 leaves persistent aggregate overprediction relative to the moving averages. Choosing a model solely from diverse search ranking would therefore overlook the contrasting diagnostic behavior.

### Fold, horizon and series behavior

| Cohort | Fold | MA(7) MAE | MA(28) MAE | Frozen direct MAE | Trial 13 MAE |
|---|---|---:|---:|---:|---:|
| diverse | fold_1 | 1.0344 | 1.0134 | 1.0132 | 1.0113 |
| diverse | fold_2 | 1.0608 | 1.0565 | 1.0179 | 1.0115 |
| diverse | fold_3 | 1.1521 | 1.0639 | 1.0347 | 1.0156 |
| lightweight | fold_1 | 2.1166 | 1.8307 | 1.8816 | 1.9338 |
| lightweight | fold_2 | 1.4819 | 1.5474 | 1.8049 | 1.7259 |
| lightweight | fold_3 | 1.5860 | 1.3761 | 1.6347 | 1.5294 |


The selected configuration improves each diverse fold versus the frozen direct model. The changes are −0.0019, −0.0064 and −0.0191 units/day, with approximately 69.6% of the pooled absolute improvement attributable to fold 3 because all three folds have equal scoring counts. Lightweight worsens in fold 1 and improves in folds 2 and 3, while MA(28) retains lower MAE than the candidate in every fold.

| Cohort | Horizon days | MA(7) MAE | MA(28) MAE | Frozen direct MAE | Trial 13 MAE | Trial 13 bias |
|---|---|---:|---:|---:|---:|---:|
| diverse | 1-7 | 1.0629 | 1.0337 | 0.9997 | 0.9965 | -0.0196 |
| diverse | 8-14 | 1.0673 | 1.0277 | 1.0349 | 1.0224 | -0.0139 |
| diverse | 15-21 | 1.1152 | 1.0564 | 1.0357 | 1.0254 | -0.0001 |
| diverse | 22-28 | 1.0844 | 1.0606 | 1.0174 | 1.0068 | -0.0654 |
| lightweight | 1-7 | 1.4963 | 1.5499 | 1.6910 | 1.6380 | +0.3650 |
| lightweight | 8-14 | 1.8293 | 1.6380 | 1.8572 | 1.8220 | +0.2493 |
| lightweight | 15-21 | 1.7167 | 1.4953 | 1.6944 | 1.6680 | +0.5124 |
| lightweight | 22-28 | 1.8704 | 1.6559 | 1.8524 | 1.7907 | +0.0508 |


Trial 13 improves diverse MAE across all four groups, 24/28 individual horizon steps versus frozen direct and 21/28 versus MA(28). It improves lightweight MAE across all four groups and 26/28 individual steps versus frozen direct, but only one step versus MA(28). On diverse, trial 13 outperforms frozen direct on 55/100 individual series and MA(28) on 58/100. On lightweight it outperforms frozen direct on 7/20 series despite the pooled improvement, and MA(28) on 13/20 despite the worse pooled result. This reflects unequal error magnitudes among series. The full trial and comparison series tables retain all observations and preserve undefined WAPE where actual totals are zero. No population-wide claim or statistical significance is supported by this small searched-fold improvement.

### Measured resources and artifact integrity

Each worker sequentially builds fold matrices and trains the existing direct model with candidate parameters. Timing covers training including native dataset creation and inference from the built forecast matrix; wall time includes lineage checks, projections, model reloads, scoring and publication. Parent and worker peak RSS are measured separately, without representing their individual maxima as a simultaneous whole-system measurement.

| Trial | Training seconds | Inference seconds | Worker peak RSS MiB | Native model bytes | Total deterministic trial bytes |
|---|---:|---:|---:|---:|---:|
| 1 | 12.890 | 0.009441 | 627.70 | 1,096,884 | 1,275,854 |
| 2 | 7.410 | 0.004297 | 554.11 | 389,233 | 529,621 |
| 3 | 8.206 | 0.005812 | 638.05 | 734,239 | 910,260 |
| 4 | 13.667 | 0.009648 | 574.62 | 764,698 | 946,039 |
| 5 | 7.708 | 0.004359 | 548.89 | 394,430 | 543,082 |
| 6 | 18.580 | 0.020551 | 585.98 | 2,106,151 | 2,287,910 |
| 7 | 16.938 | 0.012309 | 564.98 | 1,112,257 | 1,289,077 |
| 8 | 11.083 | 0.007183 | 571.34 | 574,298 | 751,073 |
| 9 | 9.886 | 0.007743 | 660.08 | 1,040,328 | 1,228,570 |
| 10 | 8.726 | 0.004349 | 555.88 | 394,744 | 537,799 |
| 11 | 16.884 | 0.019283 | 657.42 | 2,037,115 | 2,230,298 |
| 12 | 9.427 | 0.005563 | 621.17 | 736,493 | 880,953 |
| 13 | 12.011 | 0.007103 | 654.64 | 578,517 | 752,067 |
| 14 | 10.244 | 0.006978 | 660.28 | 570,027 | 734,539 |
| 15 | 14.710 | 0.010976 | 664.44 | 1,606,252 | 1,774,191 |
| 16 | 13.371 | 0.008117 | 661.23 | 837,478 | 994,310 |
| 17 | 14.117 | 0.009374 | 668.52 | 765,665 | 916,546 |
| 18 | 16.234 | 0.013445 | 664.80 | 1,114,381 | 1,290,967 |


The diverse workers took a combined 273.072 seconds elapsed, 222.093 seconds fitting, and 0.166532 seconds inference. The lightweight diagnostic took 3.468 seconds elapsed, 2.848 fitting and 0.002091 inference, with 252.41 MiB peak RSS and 557,564 bytes across three native models. The full initial search took 287.864 seconds including preparation and reporting, with 260.53 MiB parent peak RSS and 668.52 MiB maximum worker peak RSS. The selected diverse worker took 12.011 training seconds and 0.007103 inference seconds, compared with its same-run control's 12.890 and 0.009441 seconds. Its worker peak RSS was higher (654.64 versus 627.70 MiB). These are local measurements with some concurrent synthetic test activity, and do not establish a full-population runtime estimate. The 54 diverse native models total 16,853,190 bytes. All immutable search files total 21,742,492 bytes; including variable timing and two session records, the directory occupies 21,817,022 bytes of file contents.

A second invocation completed in 2.889 seconds, reused all 18 verified trials and the lightweight diagnostic, and fit zero new models. All 213 deterministic file content fingerprints matched the first run, including native models, predictions, locked selection, search configuration and summary artifacts. Resume does not retrain verified completed work. The earlier source/experiment snapshot retained 214 file metadata records and 211 content hashes unchanged; the raw evaluation CSV, prepared holdout and sample submission were checked only by metadata. All generated outputs remain Git-excluded.

### Reproduction and technical verification

```bash
ml/.venv/bin/python -m ml.m5.hyperparameter_search
# Same command resumes and verifies completed work.
ml/.venv/bin/python -m ml.m5.hyperparameter_search
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

The default directory is `ml/artifacts/m5-hyperparameter-search/direct-v1/`. Use `--trials`, `--seed`, `--threads` and a distinct `--output-dir` for a separately versioned search. The immutable `search.json` records the ordered configuration list, source fingerprints, feature schema, metric definitions, environment versions and selection rule. Every `trials/<id>/` has a checksummed manifest, three native text models, scored Parquet, five metric CSVs and separate execution timing. The `lightweight/` directory contains the diagnostic's own native models and metrics. `selected.json` binds the locked trial ID and objective to the immutable plan. The `summary/` directory contains `report.md`, trial and benchmark ranking/metric tables, comparison deltas, six deterministic plots and a checksum manifest. The seventh timing plot is under `runtime/`, with per-worker resource rows and resume counts in `execution.json` and immutable individual session records under `runs/`. Representative plots were visually reviewed.

The complete existing ML suite passed **160 tests in 20.04 seconds**, including 18 additional search regression cases. Tests cover parameter bounds and interactions, unique seeded candidates, objective ties and exclusion of failed trials, all training-label cutoffs, changed future sales and prices, physically truncated origin history, native reload and feature schema, interrupted workers, safe resume, incompatible source/cohort rejection, tampered artifact rejection, explicit failed-trial status and guarded holdout access. The previous direct, recursive and comparison regressions also pass. Dependency consistency and Git diff checks passed. Existing PyArrow sandbox-restricted CPU-information warnings and pip cache warnings were observed without blocking execution. No dependencies were installed.

### Limitations and Phase 7.6 handoff

The best search-fold MAE has selection bias because all 18 configurations use the same three diverse development folds and their outcomes determine the selected candidate. The 0.89% reduction over the original direct model is modest and the third fold contributes much of it. The 100-series diagnostic cohort is not a representative population sample, and the 20-series diagnostic is not an independent final test even without shared product/store series. Candidate capacity and runtime are useful considerations, with larger models showing no consistent benefit in this bounded joint search. Further tuning on these same folds would intensify selection bias. The Phase 7.6 audit should verify all artifacts and constraints, predeclare how the development ranking, baseline performance, per-series behavior, bias and complexity inform model selection, and decide an independent final evaluation protocol before any authorized holdout use. Keep MA(28), MA(7), the frozen direct control and trial 13 as comparators. The final holdout remains sealed and final model selection, deployment, recursive optimization and operational inventory integration remain deferred.

## Phase 7.6 — Final forecasting model selection, reproducible artifacts and ML audit

### Decision and evidence

The final Phase 7 decision retains **MA(28) as the provisional simple-model champion and optimized direct LightGBM trial 13 as the leading ML challenger**. MA(7) remains a short-horizon and intermittent-sales reference. There is no universal production-model selection.

The retrospective, cohort-wide policy requires lower pooled MAE, at least two of the three fold wins and no larger absolute bias in both cohorts before elevating ML even provisionally. The assessment also considers per-series errors, sparse-history behavior, model capacity, inference cost and selection bias. Trial 13 has the best searched diverse MAE but loses to MA(28) on every lightweight fold, with larger absolute bias in both cohorts. The moving average needs no fitted model or M5-specific category dictionary. The decision therefore retains the simple benchmark as provisional champion, packages the ML challenger for further authorized research and rules out validation-optimized per-series model switching.

The audit verified both frozen Phase 6.6 cohort fingerprints, all baseline/direct/recursive manifests and their deterministic artifacts, both Phase 7.4 comparison manifests (including the matched diagnostic), the Phase 7.5 search plan, locked selection and summary manifests, all 18 individual trial manifests, predictions and metrics, and the lightweight diagnostic. Every prediction set was aligned to the independently normalized development labels. All original metrics and the trial ranking were recomputed and the frozen control matched its prior predictions exactly. The original files were preserved. The consolidated evidence contains 70,560 scored model/target pairs across seven methods and two separate cohorts, reusing the same 1,680 and 8,400 targets per model. Cohorts are kept separate.

| Cohort | Method | MAE rank | RMSE rank | MAE | RMSE | WAPE | Signed bias |
|---|---|---:|---:|---:|---:|---:|---:|
| diverse | Optimized direct | 1 | 1 | 1.0128 | 1.8827 | 74.04% | -0.0248 |
| diverse | Frozen direct | 2 | 2 | 1.0219 | 1.9050 | 74.71% | -0.0307 |
| diverse | MA(28) | 3 | 3 | 1.0446 | 2.0186 | 76.37% | -0.0182 |
| diverse | MA(7) | 4 | 5 | 1.0824 | 2.2158 | 79.13% | -0.0188 |
| diverse | Recursive | 5 | 4 | 1.1903 | 2.0939 | 87.02% | +0.3831 |
| diverse | Seasonal naïve | 6 | 6 | 1.2464 | 2.6231 | 91.12% | -0.0188 |
| diverse | Naïve | 7 | 7 | 1.3288 | 3.0088 | 97.15% | +0.2421 |
| lightweight | MA(28) | 1 | 1 | 1.5848 | 2.7782 | 86.75% | +0.0964 |
| lightweight | MA(7) | 2 | 4 | 1.7281 | 3.3001 | 94.60% | +0.2351 |
| lightweight | Optimized direct | 3 | 2 | 1.7297 | 2.9876 | 94.69% | +0.2944 |
| lightweight | Frozen direct | 4 | 3 | 1.7738 | 3.0843 | 97.10% | +0.3017 |
| lightweight | Seasonal naïve | 5 | 6 | 1.9601 | 3.9774 | 107.30% | +0.2351 |
| lightweight | Recursive | 6 | 5 | 2.0817 | 3.4551 | 113.96% | +1.1399 |
| lightweight | Naïve | 7 | 7 | 2.2518 | 4.1126 | 123.26% | +0.7732 |


The optimized development MAE is 0.89% below frozen direct and 3.05% below MA(28) on diverse. Lightweight optimized MAE is 9.14% above MA(28). These small, mixed results carry selection bias from the 18 searched configurations. No statistical significance or population-wide generalization follows. All metrics in this section belong to the earlier fold-specific models.

| Cohort | Fold | Frozen direct MAE | Optimized MAE | MA(28) MAE |
|---|---|---:|---:|---:|
| diverse | fold_1 | 1.0132 | 1.0113 | 1.0134 |
| diverse | fold_2 | 1.0179 | 1.0115 | 1.0565 |
| diverse | fold_3 | 1.0347 | 1.0156 | 1.0639 |
| lightweight | fold_1 | 1.8816 | 1.9338 | 1.8307 |
| lightweight | fold_2 | 1.8049 | 1.7259 | 1.5474 |
| lightweight | fold_3 | 1.6347 | 1.5294 | 1.3761 |


| Cohort | Days | MA(7) MAE | MA(28) MAE | Frozen direct MAE | Recursive MAE | Optimized MAE |
|---|---|---:|---:|---:|---:|---:|
| diverse | 1-7 | 1.0629 | 1.0337 | 0.9997 | 1.0830 | 0.9965 |
| diverse | 8-14 | 1.0673 | 1.0277 | 1.0349 | 1.1807 | 1.0224 |
| diverse | 15-21 | 1.1152 | 1.0564 | 1.0357 | 1.2635 | 1.0254 |
| diverse | 22-28 | 1.0844 | 1.0606 | 1.0174 | 1.2342 | 1.0068 |
| lightweight | 1-7 | 1.4963 | 1.5499 | 1.6910 | 1.6497 | 1.6380 |
| lightweight | 8-14 | 1.8293 | 1.6380 | 1.8572 | 2.1036 | 1.8220 |
| lightweight | 15-21 | 1.7167 | 1.4953 | 1.6944 | 2.1755 | 1.6680 |
| lightweight | 22-28 | 1.8704 | 1.6559 | 1.8524 | 2.3983 | 1.7907 |


All seven methods' individual horizon, fold, series and series-fold metric tables are preserved. Optimized direct improves over MA(28) for 58/100 diverse series and 13/20 lightweight series, while aggregate MAE favors MA(28) on lightweight due to larger individual errors. Its minimum-MAE wins among all seven models are 13 diverse and 2 lightweight series (ties count for each model). The naïve method still wins or ties 42 diverse series despite its highest pooled MAE, supporting retention of the full baseline set.

The diverse optimized model leads four of ten stores (10 series and 30 series-folds each), and leads FOODS (34 series; MAE 1.3275) and HOUSEHOLD (33; MAE 0.8865). MA(7) leads HOBBIES (33; MAE 0.7995). The complete metadata tables include all model scores and counts per store, category and department. Lightweight contains one store and one food department.

History groups retain the Phase 7.4 origin-time rules. In the diverse high-zero group (50 series, 150 series-folds), MA(7) leads with MAE 0.4879, followed by optimized direct at 0.5023 and MA(28) at 0.5154. Optimized leads the 149 medium-zero series-folds (MAE 1.5313). On the lightweight medium-zero group (16 series, 48 series-folds), MA(28) leads at 1.5299 versus optimized 1.7540. The low-zero diverse group contains only one series-fold with zero realized validation sales, so the tied zero baseline MAE is insufficient for general conclusions. Group membership comes entirely from observations through each origin, with no stockout or unconstrained-demand inference.

### Frozen configuration and final development fit

The ML challenger uses the exact selected trial `trial-03548e5e8132220b`, with learning rate 0.075, 15 leaves, depth 8, minimum leaf sample count 500, 120 boosting rounds, feature fraction 1, L1 0 and L2 0.5. The frozen regression objective, 29 ordered features, eight-day origin stride, native missing-value treatment, training-only category encoder, max bin 63, deterministic column-wise CPU training, seed 42 and two threads are unchanged. Model identifier `lightgbm_direct_final`, version `m5-trial13-development-v1`, and dataset identifier `m5-phase-6.6-frozen-development-diverse` distinguish the final fit from fold models. The baseline configuration identifies MA(28) version 1.

The final fit uses only the verified diverse development bundle from 2011-01-29 (d_1) through 2016-04-24 (d_1913), with 191,300 history rows and 100 eligible identities. It uses all 23,300 eligible origin blocks and 652,400 supervised rows. The first sampled origin is d_28 and last is d_1884, so the latest training label is d_1912. The fixed eight-day stride does not place a target at d_1913; that final observed day participates in the origin history for the verification forecast. No off-stride sample or d_1914–d_1941 target was introduced. All candidate parameters were retained without tuning or early stopping. The model has 120 trees and 1,799 leaves, with a 75,678,400-byte Float32 training matrix.

The model package contains native LightGBM text, baseline configuration, selection decision, model card, future single-use holdout protocol, 14 consolidated evidence CSVs, ordered feature and input/output contracts, dataset/model versions, complete fitted identity tuple and category vocabularies, original dataset and experiment fingerprints, training boundaries, required runtime versions and artifact checksums. The origin-only verification predictions have 2,800 rows (100 × 28) from the d_1913 cutoff, no actual sales labels and no error metrics. The model package manifest and its SHA-256 sidecar are independently checked before native load; callers can also supply a trusted expected manifest digest. Native loading checks the frozen configuration, feature order, runtime versions, training dates, category mappings and complete package artifact checksums. There is no pickle or arbitrary Python object deserialization.

| Package item | Recorded value |
|---|---|
| Native text model bytes | 192,778 |
| Native text SHA-256 | `cac782cfcff3ade29d5a9ccfc8b7d365fa0c24dd8e23666206eae1d815da6eed` |
| Manifest SHA-256 | `9454342292561f929c13a7e06c239c80e5a9d237a59870c3ce5682156ca21164` |
| Deterministic package bytes | 1,404,739 |
| Deterministic files including manifest/sidecar | 23 |


### Offline inference contract and fallback

The isolated `ml/m5/final_inference.py` module accepts one already-authorized series context. It performs no authorization lookup or database access. Required JSON fields are `series_id`, `item_id`, `store_id`, `forecast_origin` (ISO calendar date), `history_days` (positive calendar span ending on origin) and an `observations` array. Optional `category_id` and `department_id` can be null or absent; native ML requires the entire fitted identity tuple. Each observation contains a unique date within the declared span, nonnegative integer `units_sold` or null, and optional exact decimal-string `sell_price` with scale at most four. Calendar features are derived from target dates using verified Gregorian rules (ISO weekday/week, day of month, month, weekend flag). The optional calendar policy is `gregorian_from_origin`. Externally supplied future sales, realized prices, event or SNAP inputs and unsupported fields are rejected.

History is densified to the declared span with unknown days left null. The previous two dated selling-price observations determine the strictly pre-origin price lag and relative change; absence stays NaN. A complete trailing 28-calendar-day observed-sales window is the conservative availability condition for either strategy. Older missing dates are allowed and retain missing-value semantics in historical feature statistics. Native inference uses the same original feature builder and ordered category encoder as fitting. An origin earlier than the final fit cutoff cannot use the trained challenger.

For success each response contains exactly 28 chronological rows with series ID, origin, target date, horizon step 1–28, finite nonnegative fractional predicted units, model ID/version and actual strategy. Response metadata includes requested strategy, status, reason, historical span, observed count and limitations. Unsupported or malformed input raises a validation error. Forecasts are observations-based expected unit sales, without prediction intervals.

| Condition | Behavior |
|---|---|
| Requested MA(28) and complete trailing history | Status ok; 28 fixed trailing-mean forecasts |
| Requested direct and eligible known identity, compatible artifact, origin at/after cutoff | Status ok; native direct 28-step forecast |
| Fewer than 28 days or any missing/unknown trailing observation | insufficient_data; no prediction rows |
| All observed sales zero with complete trailing window, direct requested | fallback to genuine zero MA(28), explicit reason |
| Unseen product/store series, incomplete or incompatible static identity | MA(28) fallback with explicit origin-only reason |
| Origin earlier than final model's training cutoff | MA(28) fallback; native fit cannot leak later training observations |
| Selling price absent | Retain missing price features; native inference remains eligible |
| Missing or incompatible model package, or unsafe native prediction | MA(28) fallback when the complete trailing window exists |

These rules do not use validation results to switch models per series. They are a cautious research availability contract. MA(7) remains a comparison reference and is not a cold-start substitute. A genuine zero is retained; unknown sales never become zero, and zero expected sales do not prove stock availability or stockout.

### Resource costs and measured final verification

The original reference resource records were verified and retained separately from deterministic final metadata. Baseline telemetry is combined across four models including verification and reporting; isolated baseline inference was not measured. Fitted-model inference times are the recorded three-fold measurements, with direct excluding feature-matrix build and recursive including feedback calculations. Times and RSS are local, contingent measurements.

| Cohort | Method | Training seconds | Inference seconds | Peak RSS MiB | Native model bytes |
|---|---|---:|---:|---:|---:|
| lightweight | Four baselines combined | No fit | Unmeasured | 184.16 | 0 |
| lightweight | Frozen direct | 3.298 | 0.003069 | 264.88 | 1,037,485 |
| lightweight | Recursive | 0.211 | 4.974368 | 258.59 | 454,333 |
| diverse | Four baselines combined | No fit | Unmeasured | 233.06 | 0 |
| diverse | Frozen direct | 13.050 | 0.009860 | 575.92 | 1,096,884 |
| diverse | Recursive | 0.608 | 25.389114 | 387.39 | 634,031 |
| diverse | Optimized direct | 12.011 | 0.007103 | 654.64 | 578,517 |
| lightweight | Optimized direct | 2.848 | 0.002091 | 252.41 | 557,564 |


The optimized model uses fewer leaves and fewer native model bytes than frozen direct, but retains training, feature, runtime and category-management overhead. Recursive fitting is inexpensive compared with direct, yet sequential rollout is much slower and less accurate in these cohorts. MA(28) remains a transparent low-complexity benchmark with complete-history requirements. The resource tradeoff supports the provisional decision, with no unsupported full-population runtime extrapolation.

| Final development package measurement | First run | Repeat |
|---|---:|---:|
| Full audit (s) | 4.192374 | 4.322926 |
| Training-example build (s) | 0.762013 | 0.765867 |
| Final fit (s) | 3.788796 | 3.822514 |
| Native batched inference, 2,800 rows (s) | 0.002095 | 0.002249 |
| Verified package load including hashes (s) | 0.005842 | 0.005599 |
| Offline interface inference, 100 series (s) | 1.080290 | 1.084605 |
| Offline feature/prediction verification (s) | 2.566858 | 2.578463 |
| End-to-end elapsed (s) | 11.510086 | 11.698339 |
| Peak process RSS (MiB) | 577.421875 | 555.968750 |


All 2,800 native batched predictions were reproduced exactly after native model reload. The offline interface independently reconstructed every series' feature matrix from the normalized development observations and matched all 2,800 individual forecasts, with zero fallbacks or negative clipping on the actual origin. The repeat fit reproduced all 23 deterministic package file checksums including the native model and unscored prediction artifact. Separate execution telemetry was refreshed. CLI checks using a private temporary development-history JSON returned 28 native forecasts and, with an intentionally missing package path, 28 explicit MA(28) fallback forecasts. The temporary check inputs and outputs were removed.

All **168 ML tests passed in 19.69 seconds** with FutureWarning promoted to error (eight new final-model/selection/inference regressions), including synthetic package tampering, configuration and feature compatibility, exact native reload and feature parity, date alignment, series isolation, invalid/optional metadata, missing history and price behavior, zero histories, safe fallback, prohibited future observations, frozen cutoff/holdout access and deterministic selection. Verified 451 original research file metadata entries and 448 unchanged content fingerprints; the sealed raw evaluation CSV, prepared holdout and sample submission were verified only by metadata. Dependency consistency and Git exclusions passed. Existing sandbox PyArrow CPU-information and pip cache warnings did not block execution.

### Reproduce the audit, package and offline inference

```bash
ml/.venv/bin/python -m ml.m5.final_model --audit-only
ml/.venv/bin/python -m ml.m5.final_model
# The same full command verifies and reproduces the existing final package.
ml/.venv/bin/python -m ml.m5.final_model
ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning
ml/.venv/bin/python -m pip check
```

The Git-excluded package is `ml/artifacts/m5-final/development-v1/`, with separate variable telemetry in `execution.json`. Its `selection_decision.md`, `model_card.md` and `holdout_protocol.md` are self-contained research documentation. The CLI accepts a local authorized history JSON and defaults to the provisional simple champion.

```bash
ml/.venv/bin/python -m ml.m5.final_inference --input /path/to/authorized-history.json
ml/.venv/bin/python -m ml.m5.final_inference --input /path/to/authorized-history.json --strategy direct \
  --manifest-sha256 9454342292561f929c13a7e06c239c80e5a9d237a59870c3ce5682156ca21164
```

The offline loader can be reused as `load_model(package_path, trusted_digest)`, with `forecast(context, loaded_model, strategy="direct")`. This supports loading once and forecasting isolated contexts using the measured native path. The interface never reads future labels.

### Future single-use evaluation and Phase 8 handoff

The final holdout d_1914–d_1941 remains sealed. The package's `holdout_protocol.md` freezes the provenance, decision, predeclared champion and challenger, target keys and pooled metric definitions before future separately authorized evaluation. Produce and fingerprint origin-only forecasts first. Open the official holdout labels once for the predefined scoring procedure, verify aligned rows and report every predeclared metric, including missingness and undefined WAPE. Do not choose configurations, tune, refit or calibrate using those scores. Subsequent algorithm or selection changes require independent evaluation data. No final holdout metric has been calculated in Phase 7.

Phase 8 must keep the FastAPI authorization and workspace resource boundary intact. A future service must validate the authenticated subject and workspace membership, map a tenant's authorized product and store identifiers to an explicitly versioned sales-series identity, and aggregate recorded unit sales per calendar day and consistent base unit. Absence must remain unknown unless transaction completeness establishes a genuine zero. Shipments and adjustments are recorded stock movements; they cannot independently establish sales demand or lost sales. Historical selling prices are separate from costs. Never map an arbitrary customer product to an M5 training identifier.

The native challenger is a restricted M5 research artifact. Commercial deployment needs applicable data/model rights and fresh customer-domain validation, a separately authorized model/version and training provenance, appropriate identity handling for unseen products, monitoring of coverage and bias and retraining criteria. The production service should receive an already-authorized context, load a trusted pinned package only where permitted, return explicit availability/model metadata and preserve existing missing-data states when input coverage fails. MA(28)'s origin-only calculation is a transparent future benchmark for authorized customer sales, subject to appropriate product validation. The existing operational schema, application, database and authentication remain untouched in this phase. Phase 8 integration and future independent evaluation require their own explicit implementation work.

## Phase 8.1 — Real customer sales foundation and forecast readiness

The operational schema at revision 0004 had no verified customer-sales dataset. Stock movements, receipts, adjustments and procurement records describe physical stock and ordering activity; none establish complete observed daily customer sales on their own. An outbound movement cannot establish that a customer purchased the quantity or reveal unmet demand. Missing observations and actual zero sales remain distinct.

The new workspace-scoped daily-sales revision table reserves exact integer recorded units, a product base-unit snapshot, UTC business date, coverage state and verified customer-source provenance. Revision 0005 is additive and the normal local table is empty. Forecast readiness evaluates the latest canonical records over 28 completed calendar dates ending at the requested origin. Unverified, partial, mismatched-unit or missing records cannot satisfy the MA(28) eligibility contract. No prediction or model invocation occurs. The normalized customer-sales source and future ingestion must establish reliable source rights, product mappings and explicit complete-date coverage.

See [Forecasting foundation](FORECASTING.md) for the customer-domain contract, private readiness API, security and migration checks. The Phase 7 artifact remains noncommercial M5 research, with the final evaluation holdout sealed. No M5 record, fitted model, training framework or result enters an operational customer workspace. The backend uses its existing Python 3.12 dependencies; all 168 isolated ML tests passed. Phase 8.2 will establish verified ingestion, source lineage and corrections; customer-specific forecasting, data rights and chronological domain evaluation remain prerequisites for future integration.

## Phase 8.4 — Challenger compatibility

The frozen direct Trial 13 challenger `lightgbm_direct_final`, version `m5-trial13-development-v1`, was fitted on the Phase 7.6 M5 development cohort. Keep it private for authorized research under the applicable M5 terms. Customer serving and redistribution rights have not been established. Its development reference is an unscored reproduction check. The sealed evaluation observations remain untouched.

### Frozen feature order and domain audit

Let t denote the last completed history date. The direct model uses the same origin history for all 28 steps. The following groups follow the native order. Names within a group are listed in order, with numeric suffixes expanded left to right.

| Positions | Frozen inputs | Availability in StockPilot |
|---|---|---|
| 1–5 | `series_id`, `item_id`, `store_id`, `category_id`, `department_id` | Exact fitted M5 vocabulary and identity tuple. Workspace product UUIDs, SKUs and category names have no valid mapping. A future model needs effective-dated product, location and classification history with an explicit unseen-identity policy. |
| 6–9 | `origin_lag_{1,7,14,28}` | Verified daily units at t, t−6, t−13 and t−27. A recorded zero is valid. Missing dates cannot be inferred from shipments. |
| 10–16 | `origin_rolling_mean_{7,14,28}`, `origin_rolling_std_{7,28}`, `origin_rolling_zero_ratio_{7,28}` | Computable from complete, consistent base-unit sales through t. |
| 17–20 | `origin_historical_observed_days`, `origin_historical_zero_ratio`, `origin_days_since_last_positive`, `origin_historical_nonzero_mean` | Expanding history from a declared start through t. Requires longer history when available. Preserve undefined positive-sale statistics. A trailing 28-day query alone cannot reconstruct these. |
| 21–23 | `origin_price_lag_1`, `origin_price_lag_1_missing`, `origin_price_relative_change_1d` | Historical selling price at t−1, its missing indicator and change versus t−2 with a positive denominator. Preserve native missing values. StockPilot lacks this dated selling-price feed. Purchase cost and future prices are invalid substitutes. |
| 24–29 | `horizon_step`, `target_day_of_week`, `target_day_of_month`, `target_month`, `target_week_of_year`, `target_is_weekend` | Known from the target dates t+1 through t+28. No event, promotion or SNAP schedule is required or accepted. |

The adapter uses all 1,913 days from 2011-01-29 to 2016-04-24 for each of 100 identities. The last 28 dates must have consecutive observations. A customer product meeting MA(28) readiness still fails the identity, rights and validation gates. The research adapter has no customer input mode.

### Trust, reproduction and performance

From the repository root, use the authorized private `ml/artifacts/m5-final/development-v1` package and `data/processed/m5-pipeline-diverse/prepared/development/sales.parquet` already prepared in earlier phases. If absent, leave the research check unavailable. Never substitute another model or select new series. The runtime must match Python 3.14.2, LightGBM 4.7.0, NumPy 2.3.5, pandas 2.3.3, PyArrow 23.0.1, SciPy 1.17.1 and Narwhals 2.31.0. The Python 3.12.16 API image has no LightGBM dependency.

```bash
ENVIRONMENT=research STOCKPILOT_M5_RESEARCH=1 OMP_NUM_THREADS=2 ml/.venv/bin/python -m ml.m5.challenger
ENVIRONMENT=test STOCKPILOT_M5_RESEARCH=1 OMP_NUM_THREADS=2 ml/.venv/bin/python -m pytest -q -W error::FutureWarning \
  ml/tests/test_m5_challenger.py \
  ml/tests/test_m5_baselines.py \
  ml/tests/test_m5_final.py::test_json_input_schema_and_observation_validation \
  ml/tests/test_m5_direct.py::test_missing_sales_price_and_unseen_category_preservation \
  ml/tests/test_m5_direct.py::test_reject_history_after_cutoff_target_dated_features_and_inconsistent_ids \
  ml/tests/test_m5_direct.py::test_clipping_negative_and_rejecting_nonfinite_predictions
```

The gate requires both the explicit opt-in and `ENVIRONMENT=research` or `test` on load and prediction. A production invocation with opt-in returned `research_disabled` and exit 2. The CLI accepts no arguments. The adapter pins manifest SHA-256 `9454342292561f929c13a7e06c239c80e5a9d237a59870c3ce5682156ca21164`, checks its sidecar, rejects path aliases and verifies size-bounded file contents before native loading from a private temporary snapshot. The Phase 7 loader checks feature order, model metadata, configuration, runtime, vocabularies and native boosting rounds. Only native text is used. The development table is read from checksum-verified bytes. No future sales or arbitrary serialized Python objects are input.

Both independent loads exactly reproduced all 2,800 versioned predictions per pass for 2016-04-25 through 2016-05-22. Each series yielded 28 aligned, finite, nonnegative values. The native file measured 192,778 bytes. Verified package loads took 12.97 and 9.67 ms within full adapter initialization times of 122.52 and 41.88 ms including fixture preparation. Median prediction time was 19.26 ms over 200 single-series calls including history and output checks. Peak local process RSS was 232.89 MiB. These are isolated measurements with two prediction threads. The 45 focused ML tests passed, including disabled mode, integrity, fallback refusal, future inputs, missing history, cross-series checks and reload. Training suites were excluded.

### Requirements before any customer challenger

Require documented training, retention and serving rights, a separately approved customer-domain version and reproducible signed-off provenance. Define the history start and minimum coverage for every series before evaluation. Require at least 28 complete attested same-unit days plus the declared expanding history and enough earlier origins for independent temporal validation. Reconstruct the features and corrections known at each origin. Validate required metadata, selling prices and missingness policies. Compare against MA(28) on identical rolling origins and horizons using MAE, RMSE, signed bias and WAPE where actual volume is positive. Check coverage, zero-heavy groups, cold starts and per-segment regressions. Set acceptance thresholds, latency and resource budgets, monitoring, fallback disclosure and rollback criteria before deployment. Record the approved version and accountable release decision. M5 performance alone cannot establish any of these conditions.

## Phase 8.6 operational boundary

Customer results remain MA(28) on eligible observed sales. Daily expectations are the integer window total divided by 28, including explicit zeros. The horizon total is the exact window sum. Latest corrections can revise past inputs, so this snapshot cannot reconstruct what a model knew on a past date. No lost-sales, availability or stockout labels follow from a zero sale. The 45 focused research contract tests passed on authorized development fixtures. No training, tuning or evaluation holdout reads occurred. The M5 usage restrictions and customer deployment gates above remain in effect.
