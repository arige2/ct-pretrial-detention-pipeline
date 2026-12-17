# Connecticut Pretrial Detention Pipeline

![CI](https://github.com/arige2/ct-pretrial-detention-pipeline/actions/workflows/ci.yml/badge.svg?branch=main)

**Question:** Who is sitting in a Connecticut jail *before trial*, and how many people stay there for weeks only because they can't pay a small bond?

This project builds an end-to-end data pipeline on the State of Connecticut's public
*Accused Pretrial Inmates* dataset (CT Open Data, `b674-jy6w`, updated nightly by the
Department of Correction). It lands the data in an Azure data lake, cleans and models it
with dbt, streams daily changes through Kafka to raise alerts, answers bail-law questions
with a local RAG assistant, and shows the results in a Power BI web report.

> Personal portfolio project built on public data. People in the dataset are identified only
> by the state's coded IDs, and everything published here is aggregated. Not legal advice.

## Key findings (Jan 1, 2025 to Dec 16, 2026)

| Finding | Number |
|---|---|
| People held pretrial on Dec 16, 2026 | **3,049** (down from 3,965 on Jan 1, 2025, about -23%) |
| Average people held per day | **3,532** |
| Stuck on a low bond today (bond ≤ $5,000, held 31-365 days, no detainer) | **43** (1.4%), average **48** per day |
| Jails holding the most of them | Garner 10, Hartford CC 9, York CI 9, Bridgeport CC 7, New Haven CC 5 |
| Median days held (finished stays), bond ≤ $5,000 | **11** days (90th percentile 98) |
| Median days held, bond $5,001-$50,000 | **22** days (p90 125) |
| Median days held, bond over $50,000 | **60** days (p90 281); felonies over $50,000: **78** |

**Why the "stuck on a low bond" rule is strict:** a simple rule (bond ≤ $5,000 and held over
30 days) flagged 70 people. 25 of them had been held over a year or had a *detainer* (another
agency's hold), so the low bond was not what kept them in jail. Removing those gives 43.

![Power BI report](docs/images/powerbi_report.png)

## Architecture

```
CT Open Data API (Socrata, 50k rows/page)
        │  Azure Data Factory copy activity (REST → Parquet, pagination)
        ▼
ADLS Gen2  ctpretriallake / bronze        ← raw layer (Azure)
        │  download parquet to data/bronze/
        ▼
DuckDB + dbt  staging → marts (21 tests)  ← clean + model (local, free)
        ├──► Kafka (Docker): replay daily snapshots → low-bond alerts
        ├──► export_marts.py → docs/data/*.csv (aggregates only) → Power BI web
        └──► RAG: CT bail statutes (Ch. 960) → local embeddings → llama3.2 answers with citations
```

| Layer | Tools |
|---|---|
| Ingestion | Azure Data Factory (REST linked service, managed identity to the lake), ARM template in `adf/` |
| Storage | Azure Data Lake Storage Gen2 (hierarchical namespace), Parquet |
| Transform | dbt-core 1.9.4 + dbt-duckdb 1.9.1, DuckDB 1.1.3 |
| Streaming | Apache Kafka 3.9.0 (KRaft, Docker), confluent-kafka 2.6.1 |
| AI | Ollama: `nomic-embed-text` embeddings, `llama3.2:3b` answers, DuckDB vector search |
| BI | Power BI web (semantic model from the CSVs in `docs/data`) |
| Quality | dbt tests, pytest, GitHub Actions CI |

## 1. Ingestion: Azure Data Factory to ADLS Gen2

The pipeline `pl_ingest_ct_pretrial` calls the API with
`$where=download_date>='2025-01-01'&$order=:id&$limit=50000` and pages with an
`AbsoluteUrl.{offset}` range rule (0 to 2,600,000, step 50,000). It wrote **2,472,857 rows**,
exactly matching the API's own `count(*)`.

**Bug found and fixed:** the first version used a *query-parameter* pagination rule. It ran
green but silently fetched page 1 again and again (2,650,000 rows = 53 × the same 50,000).
The row-count check against the API caught it, and putting `$offset={offset}` in the URL fixed it.

![Azure Data Factory: pipeline and datasets](docs/images/adf_factory.png)

The factory is exported as an ARM template in [`adf/`](adf/), so it can be redeployed.
The Azure free trial ends in Dec 2026. After that, everything downstream still runs locally
from the Parquet file.

## 2. Transform: dbt on DuckDB

| Model | What it is |
|---|---|
| `stg_ct_pretrial__snapshots` | One row per person per day. Removes exact duplicates, parses bond and age, splits the offense text from its class code (e.g. `DF` = class D felony), flags `is_stuck_on_low_bond` |
| `fct_daily_population` | People held, median days held and low-bond counts per day |
| `fct_stays` | One row per stay (person + admission date): first/last seen, days held, latest bond and offense |
| `mart_low_bond_today` | Per jail, on the latest day |
| `mart_facility_month` | Monthly averages per jail |

**Data quality finding:** the state published three days twice (2025-06-17, 2025-08-24,
2026-03-23), adding **10,903 exact duplicate rows**. Staging removes them, and a singular test
(`assert_no_rows_lost_in_dedupe`) proves no real person-day was lost.

The thresholds ($5,000, 30 days, 365 days) are dbt `vars` in `dbt_project.yml`, so they can be changed in one place.
`dbt build` on the real data: **PASS=21, ERROR=0**.

## 3. Streaming: Kafka low-bond alerts

`kafka_producer.py` replays each day's snapshot onto the topic `pretrial.snapshots`, as if the
nightly file were arriving live. `kafka_alerts.py` (consumer group `low-bond-alerts`) raises **one
alert per stay**, on the first day a person becomes "stuck on a low bond". It writes to
`pretrial.alerts` and `data/alerts/low_bond_alerts.csv`. The alert logic lives in
`alert_rules.py` as pure Python with unit tests.

Real run over the last 30 days: **93,364 snapshots read, 88 alerts raised.**

## 4. AI: RAG over Connecticut bail law

`rag_build.py` indexes the bail sections of the Connecticut General Statutes, Chapter 960
(Sec. 54-53 to 54-69b): **26 sections, 103 chunks**, embedded locally with `nomic-embed-text`
and stored in DuckDB. `rag_ask.py` retrieves the top 4 chunks with cosine similarity and asks
`llama3.2:3b` to answer **only from those excerpts, with section citations**:

```
python src/rag_ask.py "What happens to the bond if the defendant does not show up in court?"
```

Six "golden" retrieval tests check that the right section comes back for known questions.
Everything runs on a laptop, with no paid API.

## 5. Power BI web

`export_marts.py` writes four small aggregated CSVs to `docs/data/` (no person-level rows).
The Power BI semantic model reads them from GitHub. The report shows: people held today,
people stuck on a low bond, the daily population trend, stuck people by jail, and median days
held by bond size and offense level.

## Tests and CI

- **pytest:** 17 tests locally (5 statute-parser, 6 alert-rule, 6 RAG retrieval). The RAG tests skip in CI because there's no Ollama there.
- **dbt:** 21 data tests (unique/not-null keys, accepted values, no negative days, no rows lost in dedupe).
- **GitHub Actions** (`.github/workflows/ci.yml`): compiles every Python file, runs pytest, builds a small **fake** bronze file (`make_sample_data.py`: 40 invented people over 60 days, with one day doubled on purpose), then runs `dbt build` on it. CI needs no Azure, Kafka or real data.

## Run it yourself

```bash
git clone https://github.com/arige2/ct-pretrial-detention-pipeline
cd ct-pretrial-detention-pipeline
python3.10 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Option A: real data (download the ADF parquet, or any export of b674-jy6w) to data/bronze/ct_pretrial.parquet
# Option B: fake data
python src/make_sample_data.py

dbt build --project-dir dbt --profiles-dir dbt
python src/show_findings.py
pytest -q

# Kafka alerts
docker compose up -d
python src/kafka_producer.py --days 30
python src/kafka_alerts.py

# RAG (needs Ollama with nomic-embed-text and llama3.2:3b)
python src/rag_build.py
python src/rag_ask.py "Can a defendant ask the court to change their bail conditions?"
```

## Honest limits

- The dataset is a daily snapshot of who is held. It doesn't say *why* someone wasn't released, so "stuck on a low bond" is a strong signal, not proof.
- `detainer` is the only field showing another agency's hold. Other holds (e.g. a separate sentence) can still hide in the data, which is why stays over 365 days are excluded.
- Finished-stay lengths only count stays that started and ended inside the window, so very long stays are under-counted.
- The RAG assistant summarizes statute text and is not legal advice.

## Data source

State of Connecticut, Department of Correction: *Accused Pretrial Inmates in Correctional
Facilities*, [data.ct.gov/d/b674-jy6w](https://data.ct.gov/Public-Safety/Accused-Pretrial-Inmates-in-Correctional-Facilities/b674-jy6w).
Connecticut General Statutes, [Chapter 960](https://www.cga.ct.gov/current/pub/chap_960.htm).

## License

MIT
