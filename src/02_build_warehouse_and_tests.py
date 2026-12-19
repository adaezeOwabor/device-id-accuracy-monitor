import os
import sqlite3
import pandas as pd

DB_PATH = os.path.join("data", "device_accuracy.db")
CSV_PATH = os.path.join("data", "raw_identification_events.csv")
SQL_PATH = os.path.join("sql", "01_dbt_style_models.sql")


def run_quality_tests(conn):
    print("\n--- Running Automated Data Quality Tests ---")
    tests = [
        (
            "unique_request_id",
            "SELECT COUNT(*) - COUNT(DISTINCT request_id) FROM raw_identification_events;",
            0,
        ),
        (
            "not_null_visitor_id",
            "SELECT COUNT(*) FROM raw_identification_events WHERE visitor_id IS NULL;",
            0,
        ),
        (
            "not_null_customer_account_id",
            "SELECT COUNT(*) FROM raw_identification_events WHERE customer_account_id IS NULL;",
            0,
        ),
        (
            "confidence_score_bounds_0_to_1",
            "SELECT COUNT(*) FROM raw_identification_events WHERE confidence_score < 0 OR confidence_score > 1;",
            0,
        ),
    ]

    for name, query, expected in tests:
        actual = conn.execute(query).fetchone()[0]
        status = "PASS" if actual == expected else "FAIL"
        print(f"[{status}] {name}: found {actual} violations (expected {expected})")

    null_ip_count = conn.execute(
        "SELECT COUNT(*) FROM raw_identification_events WHERE ip_type IS NULL;"
    ).fetchone()[0]
    print(f"[WARN] null_ip_type_rate: {null_ip_count} rows ({null_ip_count/1000:.2f}%) coalesced to 'unknown'")


def main():
    df = pd.read_csv(CSV_PATH)
    conn = sqlite3.connect(DB_PATH)

    df.to_sql("raw_identification_events", conn, if_exists="replace", index=False)
    print(f"Loaded {len(df):,} rows into {DB_PATH}")

    with open(SQL_PATH, "r", encoding="utf-8") as f:
        sql_script = f.read()

    conn.executescript(sql_script)
    print("Built staging view and aggregate marts: stg_identification_events, fct_daily_customer_accuracy, fct_error_root_causes")

    run_quality_tests(conn)

    # Preview top 5 worst customer-days by error count
    print("\n--- Top 5 Highest-Error Customer Days ---")
    sample = pd.read_sql_query(
        """
        SELECT event_date, customer_id, total_requests, fn_fragmentation_count, fp_collision_count, accuracy_rate
        FROM fct_daily_customer_accuracy
        ORDER BY total_errors DESC
        LIMIT 5;
        """,
        conn,
    )
    print(sample.to_string(index=False))

    conn.close()


if __name__ == "__main__":
    main()