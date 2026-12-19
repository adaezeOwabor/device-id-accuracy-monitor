<div align="center">

# 🔎 Device ID Accuracy & Customer Health Monitor

### Catching identification errors, finding their root causes and briefing customers: SQL Server · Python · Streamlit

![SQL Server](https://img.shields.io/badge/MS%20SQL%20Server-Staging%20%2B%20Marts-CC2927?logo=microsoftsqlserver&logoColor=white)
![Python](https://img.shields.io/badge/Python-pandas%20%7C%20numpy-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Investigation%20Portal-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Heatmaps%20%26%20Trends-3F4F75?logo=plotly&logoColor=white)

**[🚀 Live Investigation Portal](https://device-id-accuracy-monitor.streamlit.app/)** *(replace with your deployed Streamlit URL)* · [🔍 SQL Models](sql/02_dbt_style_models.sql) · [📈 Anomaly Detection](src/03_anomaly_detection.py) · [🖥️ App](app.py)

<img src="docs/portal_overview.png" width="900" alt="Investigation portal overview">

</div>

> **Note on data:** all events are **synthetically generated** (seeded, fully reproducible) with three deliberately planted failure modes. Results show how the monitoring method works, not real-world error rates.

---

## 📌 TL;DR

| | |
|---|---|
| **Scenario** | A device-identification API serves 15 enterprise customers. When it fragments one visitor into many IDs (false negative) or merges different visitors into one (false positive), customers lose trust. This project detects those failures early and explains *why* they happen |
| **Scale** | **100,000** identification events · **15** customers across 7 industries · **90** days (Sep 20 – Dec 18, 2026) |
| **Pipeline** | Python event generator → MS SQL Server (`DeviceAccuracyDW`) → staging view + 2 mart tables → rolling z-score anomaly detection → Parquet snapshots → Streamlit portal |
| **Headline** | Portfolio accuracy **96.50%**: **2,178** false-negative fragmentations (2.18%) and **1,324** false-positive collisions (1.32%) |
| **Root causes found** | Safari 18.0 error rate jumped to **43.7%** during its patch wave (vs 2.8% outside it); Fintech VPN/proxy traffic errs at **34.3%** (vs 2.5% for other Fintech traffic); `cust_04_acme_pay` incognito traffic errs at **53.1%** during its spike (vs 3.1% outside it) |
| **Alerting** | 7-day rolling z-score flags **14** customer-day anomalies (`z ≥ 2.0` and error rate ≥ 5%). Tested against the planted ground truth, the detector catches the onset of incidents but misses most of their duration (see [§4.3](#43-how-well-does-the-detector-work)) |

---

## 📑 Table of Contents

1. [Background & Business Questions](#1-background--business-questions)
2. [Key Findings](#2-key-findings)
3. [Recommendations](#3-recommendations)
4. [Anomaly Detection](#4-anomaly-detection)
5. [Architecture, Data Model & Engineering Safeguards](#5-architecture-data-model--engineering-safeguards)
6. [Investigation Portal (Streamlit)](#6-investigation-portal-streamlit)
7. [Repository Structure](#7-repository-structure)
8. [How to Reproduce](#8-how-to-reproduce)
9. [Caveats & Limitations](#9-caveats--limitations)
10. [Next Steps](#10-next-steps)

---

## 1. Background & Business Questions

An identification service assigns each visitor a persistent ID. Two kinds of mistakes hurt customers:

| Error | Plain-English meaning | Customer impact |
|---|---|---|
| **False negative (fragmentation)** | The same visitor receives a *new* ID | Fraud rules and personalization lose history; one person looks like many |
| **False positive (collision)** | Different visitors receive the *same* ID | Innocent users get blocked or linked to someone else's activity |

Written from the viewpoint of an internal **Identification Accuracy & Customer Success** team, this project answers four questions:

| Area | Question |
|---|---|
| 📊 **Health** | How accurate is identification overall, per customer and per day, and how stable is model confidence? |
| 🚨 **Detection** | Can we flag a customer's accuracy drop automatically, before the customer reports it? |
| 🧭 **Root cause** | Which browsers, network types and session modes drive the errors? |
| 🗣️ **Communication** | How can the team turn raw metrics into a clear, plain-English brief for each customer? |

---

## 2. Key Findings

### 2.1 Portfolio accuracy

| Outcome | Events | Share |
|---|---:|---:|
| ✅ Correct identification | 96,498 | 96.50% |
| ⚠️ False-negative fragmentation | 2,178 | 2.18% |
| ⚠️ False-positive collision | 1,324 | 1.32% |
| **Total** | **100,000** | 100% |

### 2.2 Three root causes, each traced to a planted failure

| # | Root cause | Window | Affected events | Error rate during incident | Error rate otherwise |
|:--:|---|---|---:|---:|---:|
| 1 | **Safari 18.0 privacy patch wave** (fragmentation) | Days 60–72 (Nov 19 – Dec 1) | 1,399 | **43.7%** | 2.8% (same browser, other days) |
| 2 | **Fintech VPN/proxy IP clusters** (collisions) | Whole period | 2,572 | **34.3%** | 2.5% (other Fintech traffic), 3.1% (VPN traffic at non-Fintech customers) |
| 3 | **Incognito fragmentation at `cust_04_acme_pay`** | Days 40–55 (Oct 30 – Nov 14) | 192 | **53.1%** | 3.1% (same segment, other days) |

- **Fintech is the portfolio's weak spot.** It is **29.1%** of traffic but **44.4%** of all errors and **73.6%** of the collisions. The three Fintech customers have the highest overall error rates (5.2%–5.6%).
- **Each incident hits one segment hard.** In the Safari wave, other browsers stayed at about 3.0% error, which shows the problem is specific to Safari 18.0 and not platform-wide. Acme's non-incognito traffic in its spike window ran at 1.8%.
- **Confidence scores drop on errors.** Average confidence is **0.960** on correct events, **0.639** on fragmentations and **0.722** on collisions, so confidence drift is a useful early signal. *(In this synthetic data the separation is perfect by construction; see Caveats.)*

### 2.2b Counts vs rates: why the biggest numbers are not the biggest problems

Ranking by raw error **count** points at the busiest segments. Ranking by error **rate** points at the real problems:

| Segment | Errors | Share of traffic | Error rate |
|---|---:|---:|---:|
| Chrome 130 (most errors by count) | 1,030 | 34.2% | **3.01%** |
| **Safari 18.0** | 854 | 10.0% | **8.56%** |
| Chrome 131 | 642 | 22.0% | 2.92% |
| `residential` IPs (most errors by count) | 1,371 | 51.7% | **2.65%** |
| **`vpn_proxy` IPs** | 1,083 | 9.0% | **11.98%** |

Chrome 130 and residential traffic top the count rankings because they are the largest segments, and their rates sit at the portfolio baseline (about 3%). **Safari 18.0** errs at about 3× that baseline and **VPN/proxy** traffic at about 4×.

### 2.3 Detected anomalies (`z ≥ 2.0` and error rate ≥ 5%)

| Date | Customer | Requests | FN | FP | Accuracy | z | In a planted incident window? |
|---|---|---:|---:|---:|---:|---:|:--:|
| 2026-11-19 | `cust_03_swiftremit` | 82 | 8 | 4 | **85.37%** | 2.16 | ✅ Safari wave onset |
| 2026-11-21 | `cust_14_ticketwave` | 39 | 4 | 0 | 89.74% | 2.00 | ✅ Safari wave |
| 2026-11-19 | `cust_15_medportal` | 40 | 3 | 1 | 90.00% | 2.09 | ✅ Safari wave onset |
| 2026-10-31 | `cust_04_acme_pay` | 80 | 8 | 0 | **90.00%** | 2.14 | ✅ Incognito spike |
| 2026-11-19 | `cust_05_cartly` | 81 | 6 | 1 | 91.36% | 2.13 | ✅ Safari wave onset |
| 2026-11-17 | `cust_11_cloudhr` | 38 | 3 | 0 | 92.11% | 2.22 | — |
| 2026-12-10 | `cust_09_cryptonest` | 67 | 5 | 0 | 92.54% | 2.01 | — |
| 2026-11-02 | `cust_13_betfairx` | 60 | 3 | 1 | 93.33% | 2.10 | — |
| 2026-10-19 | `cust_15_medportal` | 45 | 2 | 1 | 93.33% | 2.16 | — |
| 2026-10-07 | `cust_12_deskflow` | 60 | 4 | 0 | 93.33% | 2.27 | — |
| 2026-10-05 | `cust_11_cloudhr` | 48 | 2 | 1 | 93.75% | 2.04 | — |
| 2026-12-08 | `cust_08_flygrid` | 65 | 2 | 2 | 93.85% | 2.14 | — |
| 2026-09-30 | `cust_06_luxemarket` | 67 | 4 | 0 | 94.03% | 2.17 | — |
| 2026-09-29 | `cust_08_flygrid` | 68 | 3 | 1 | 94.12% | 2.13 | — |

The two headline incidents are `cust_03_swiftremit` dropping to **85.37%** accuracy on **November 19** (the first day of the Safari 18.0 wave, with 4 VPN collisions on top of 8 fragmentations) and `cust_04_acme_pay` hitting **90.00%** on **October 31** during its incognito wave.

---

## 3. Recommendations

| # | Action | Owner | Evidence |
|:--:|---|---|---|
| **1** | **Ship a Safari 18.0 fingerprinting fix or workaround** and notify affected customers during rollouts of new browser versions | Identification Engineering | Safari 18.0 errors hit 43.7% in the wave vs 2.8% otherwise; other browsers were unaffected |
| **2** | **Handle VPN/proxy traffic as a special case for Fintech**: tighter collision checks and a "shared exit IP" signal in the API response | Identification Engineering + Fintech Customer Success | Fintech VPN traffic errs at 34.3%, versus 2.5% for the rest of Fintech traffic |
| **3** | **Write customer playbooks** for the three failure patterns (browser release, shared IPs, incognito) so a Customer Success manager can send an explanation within hours | Customer Success | Each incident has a clear signature in the root-cause mart (browser, IP type, incognito) |
| **4** | **Upgrade alerting**: compare each day with the *previous* weeks, not a window that includes the day itself, and add a portfolio-level alert for segment-wide shifts like the Safari wave | Data & Analytics | The current detector flags 5 of 211 incident customer-days (§4.3) |
| **5** | **Watch confidence drift as a second alert signal** alongside error rate | Data & Analytics | Confidence averages 0.96 on clean events and 0.64–0.72 on errors |

---

## 4. Anomaly Detection

### 4.1 Method (`src/03_anomaly_detection.py`)

For each customer, on daily error rate (`1 − accuracy_rate`):

1. Compute a **7-day rolling mean and standard deviation** (`min_periods=3`).
2. Compute `z = (error_rate − rolling_mean) / rolling_std`.
3. Flag the day as an **anomaly** when **`z ≥ 2.0` and `error_rate ≥ 0.05`**. The 5% floor stops tiny fluctuations at near-zero error from raising alerts.

### 4.2 Output
- **14** customer-day anomalies (table in §2.3).
- Two Parquet snapshots in `data/processed/` for the app: `daily_customer_accuracy.parquet` (**1,350** rows: 15 customers × 90 days) and `error_root_causes.parquet` (**37,509** rows).

### 4.3 How well does the detector work?

Because the incidents were planted, the detector can be scored against ground truth. There are **211** incident customer-days: the Safari wave affects all 15 customers for 13 days (195), plus Acme's incognito spike for 16 days.

| Result | Value |
|---|---:|
| Anomalies flagged | 14 |
| Flags that fall inside a planted incident window | 5 |
| Incident customer-days flagged | 5 of 211 (**2.4%**) |
| Flags outside incident windows (likely random noise) | 9 |

**Why so few?** The 7-day window includes the day being tested. With 7 points, the largest possible z-score is about **2.27** (`6 ÷ √7`), and the highest observed value is exactly 2.27. The threshold of 2.0 sits near that ceiling, so only a sharp one-day jump can pass it. After the first bad day, the rolling baseline absorbs the incident and later days no longer look unusual. That is why the detector flags the **onset** of the Safari wave (Nov 19) and the first day of Acme's spike (Oct 31), but not the rest of each incident. Fixing this is the first item under Next Steps.

---

## 5. Architecture, Data Model & Engineering Safeguards

### Pipeline

```mermaid
flowchart TD
    A[01_generate_events.py<br/>100,000 synthetic events] --> B[data/raw_identification_events.csv]
    B --> C[02_load_to_sql.py<br/>explicit column types]
    C --> D[(SQL Server<br/>DeviceAccuracyDW)]
    D --> E[stg_identification_events<br/>staging view]
    E --> F[fct_daily_customer_accuracy<br/>1,350 rows]
    E --> G[fct_error_root_causes<br/>37,509 rows]
    F --> H[03_anomaly_detection.py<br/>7-day rolling z-score]
    G --> H
    H --> I[Parquet snapshots<br/>data/processed/]
    I --> J[app.py<br/>Streamlit portal]
```

### Data model

| Object | Type | Grain | Purpose |
|---|---|---|---|
| `raw_identification_events` | Table | 1 row per event (100,000) | Untouched landing data |
| `stg_identification_events` | View | 1 row per event | Cleaned types, error flags and combined browser label |
| `fct_daily_customer_accuracy` | Table | customer × day (1,350) | Requests, errors, FN/FP counts, accuracy, FN rate, FP rate, average confidence |
| `fct_error_root_causes` | Table | day × customer × browser × IP type × incognito (37,509) | Slices used to explain *why* errors happen |

The staging view defines an **error** as `visitor_id <> true_baseline_visitor_id`. Fragmentations and collisions are then split with the `planted_error_type` label.

### Engineering safeguards

| Safeguard | What was done | Why it matters |
|---|---|---|
| **Explicit column types** (`02_load_to_sql.py`) | `browser_version` is read as text and stored as `VARCHAR(20)`; `confidence_score` is `FLOAT` | Versions like `17.6` and `130` would otherwise be guessed as numbers, merging or distorting `Safari 17.6` and `Chrome 130` |
| **Missing values handled** | About 0.4% of events (369) have no IP type; the staging view maps them to `'unknown'`, and `confidence_score` uses `TRY_CAST` | Rows are kept instead of dropped |
| **Non-destructive staging** | Cleaning lives in a view over the raw table | Raw data stays untouched and traceable |
| **Re-runnable SQL** | `IF OBJECT_ID(...) DROP` before each build | The models can be rebuilt safely at any time |
| **Reproducible data** | Fixed seed (`42`) regenerates the exact same 100,000 events | Anyone can verify the numbers in this README |
| **Row-count checks** | Verification query expects 100,000 / 1,350 / 37,509 rows | Quick proof the pipeline ran correctly |
| **Cloud-safe dependencies** | `pyodbc` and `sqlalchemy` stay out of `requirements.txt`; the app reads Parquet snapshots | Avoids ODBC build failures on Streamlit Community Cloud (Linux) |

> The SQL models are **"dbt-style"**: a staging layer plus fact tables, written in plain T-SQL. dbt itself is not used.

---

## 6. Investigation Portal (Streamlit)

`app.py` is a dark-themed monitoring and root-cause cockpit (IBM Plex Sans) that reads the Parquet snapshots:

| Component | What it does |
|---|---|
| **Sidebar filters** | Customer selector and time window (All data, Last 30 / 14 / 7 days, Custom), plus the data range shown (Sep 20 – Dec 18, 2026) |
| **KPI strip** | Requests (100,000), accuracy (96.50%), FN fragmentation (2,178), FP collision (1,324) and anomaly days (14), each with a period-over-period comparison and a "no anomalies in the last 7 days" status |
| **Overview tab** | Daily accuracy with a 7-day trend line and red markers on flagged days, an annotation for the biggest one-day drop (5.2 pts), and a customer health table with accuracy bars and daily trend sparklines |
| **Root Causes tab** | Top affected browser, top IP segment and incognito share, then errors by browser version, errors by IP segment, an error-mix donut (62.2% FN / 37.8% FP) and a browser × IP heatmap |
| **Incidents tab** | Queue of 14 flagged days across 11 customers, with FN/FP counts, accuracy and z-score, and a CSV download |
| **Customer Success brief** | Generates a plain-English summary for the current selection, with a recommended next step and a `.txt` download |

### Screenshots

**Overview:** daily accuracy with a 7-day trend and red flag bars. Accuracy falls from about 97% to about 93% after Nov 19 (the Safari 18.0 wave) and recovers by early December, when the wave ends.

![Overview tab](docs/portal_overview.png)

**Root causes:** errors by browser version and IP segment. VPN/proxy errors are mostly collisions (orange), while residential errors are mostly fragmentations (blue).

![Root causes tab](docs/portal_root_causes.png)

**Incidents:** the flagged-day queue with industry, FN/FP counts, accuracy and z-score, led by `cust_03_swiftremit` on Nov 19 (85.4% accurate). Exportable to CSV.

![Incidents tab](docs/portal_incidents.png)

**Customer Success brief:** a copy-and-paste summary for a ticket or email.

![Customer Success brief tab](docs/portal_customer_brief.png)


---

## 7. Repository Structure

```text
device-id-accuracy-monitor/
├── data/
│   ├── raw_identification_events.csv       # generated in Step 2 (gitignored)
│   └── processed/
│       ├── daily_customer_accuracy.parquet # app snapshot (1,350 rows)
│       └── error_root_causes.parquet       # app snapshot (37,509 rows)
├── sql/
│   ├── 01_create_database.sql              # creates DeviceAccuracyDW
│   └── 02_dbt_style_models.sql             # staging view + 2 fact tables + row-count check
├── src/
│   ├── 01_generate_events.py               # 100,000 synthetic events with 3 planted incidents
│   ├── 02_load_to_sql.py                   # CSV → SQL Server with explicit types
│   └── 03_anomaly_detection.py             # rolling z-score + Parquet export
├── docs/                                   # portal screenshots used in this README
│   ├── portal_overview.png
│   ├── portal_root_causes.png
│   ├── portal_incidents.png
│   └── portal_customer_brief.png
├── playbooks/                              # customer-communication playbooks
├── app.py                                  # Streamlit investigation portal
├── requirements.txt                        # runtime packages for the app
└── README.md
```

---

## 8. How to Reproduce

**Prerequisites:** Python 3.10+, SQL Server (Express or Developer) with SSMS or Azure Data Studio, and [ODBC Driver 17 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server). In `src/02_load_to_sql.py` and `src/03_anomaly_detection.py`, set `SERVER` to your instance (the project used `MY-DEVICE\SQLEXPRESS`).

**Option A: run only the portal** (uses the committed Parquet snapshots, no database needed)
```bash
pip install -r requirements.txt     # pandas, numpy, plotly, pyarrow, streamlit
py -m streamlit run app.py
```

**Option B: rebuild the full pipeline**
```bash
pip install -r requirements.txt sqlalchemy pyodbc   # ETL needs the database connectors too
```

1. **Create the database.** Run `sql/01_create_database.sql` in SSMS.
2. **Generate events:** `py src\01_generate_events.py` → `Generated 100,000 rows`
3. **Load to SQL Server:** `py src\02_load_to_sql.py`
4. **Build the models.** Run `sql/02_dbt_style_models.sql` in SSMS. The final query should return:

   | Table | Expected rows |
   |---|---:|
   | `raw_identification_events` | 100,000 |
   | `fct_daily_customer_accuracy` | 1,350 |
   | `fct_error_root_causes` | 37,509 |

5. **Detect anomalies and export snapshots:** `py src\03_anomaly_detection.py` → `Detected 14 customer-day anomalies`
6. **Launch the portal:** `py -m streamlit run app.py`

**Deploy to Streamlit Community Cloud:** push the repo (including `data/processed/*.parquet`), choose branch `main` and main file `app.py` at [share.streamlit.io](https://share.streamlit.io), then click **Deploy**.

---

## 9. Caveats & Limitations

- **Synthetic data.** The three failure modes were planted by the generator, so the root causes are easy to find. Real systems have messier, overlapping causes.
- **Ground truth is only known in simulation.** Accuracy here compares the returned ID to `true_baseline_visitor_id`. In production, the true visitor identity is not observable, and accuracy has to be estimated indirectly.
- **Confidence separates errors perfectly by construction.** Every correct event scores 0.92 or higher and every error 0.84 or lower. Real confidence scores overlap far more.
- **Small daily samples.** A customer-day averages about 74 requests, so one or two errors can move the daily rate by a point or more. This produces noise-driven flags (9 of the 14).
- **Alerting is near its mathematical ceiling.** See §4.3: with the current-day-included 7-day window, `z ≥ 2.0` is almost the largest value reachable (2.27).
- **The portal ranks by count, not rate.** "Top affected browser: Chrome 130" and "top IP segment: residential" simply reflect the largest segments (see §2.2b). The brief's recommended next step (check Chrome 130 privacy changes) follows from that ranking, while the rates point to Safari 18.0 and VPN/proxy traffic.
- **Two accuracy figures.** The KPI strip shows **96.50%** (all requests pooled) while the brief's "average accuracy" reads **96.75%**, the simple average of daily customer accuracies. Small days weigh as much as large ones in the second figure.
- **The portal shows snapshots.** `app.py` reads Parquet files, not the live database. Results update only when `03_anomaly_detection.py` is re-run.
- **One fixed random seed.** Findings come from one simulated run; they are reproducible but not a statistical sample of many runs.

---

## 10. Next Steps

- [ ] **Rank by error rate in the portal** (or show count and rate together) so the top-affected callouts and the brief's recommendation point at Safari 18.0 and VPN/proxy traffic.
- [ ] **Use one accuracy definition** (pooled, volume-weighted) across the KPI strip and the brief.
- [ ] **Fix the baseline.** Compute rolling statistics on *previous* days only (shifted by one day) and use a longer window. A quick re-test with a 28-day prior baseline and `z ≥ 3` flagged 33 customer-days, 23 of them inside incident windows, against 5 of 14 today.
- [ ] **Add a portfolio and segment level alert** (e.g. error rate for "Safari 18.0" across all customers) so a wave like the Safari incident triggers on day one.
- [ ] **Add a minimum-volume rule** so low-traffic customer-days don't raise noisy alerts.
- [ ] **Write the playbooks** in `playbooks/` for the three failure patterns.
- [ ] **Add realistic confidence overlap** to the generator so confidence drift has to earn its place as a signal.
- [ ] **Add tests** for the row-count checks and for the detector (does it flag the planted incidents?).
- [ ] **Alert delivery:** send flagged incidents to Slack or email.

---

<div align="center">

**Built by Adaeze Celine Owabor** · [GitHub](https://github.com/adaezeOwabor) · [LinkedIn](https://linkedin.com/in/your-profile)

*Open to Data Analyst · Analytics Engineer · Data Quality & Monitoring roles.*

</div>
