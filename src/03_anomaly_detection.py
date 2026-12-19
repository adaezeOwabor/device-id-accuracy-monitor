import os
import numpy as np
import pandas as pd
from sqlalchemy import create_engine

SERVER = r"MY-DEVICE\SQLEXPRESS"  # match your local SSMS server name
DATABASE = "DeviceAccuracyDW"
OUT_DIR = os.path.join("data", "processed")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    conn_str = (
        f"mssql+pyodbc://@{SERVER}/{DATABASE}"
        "?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes"
    )
    engine = create_engine(conn_str)

    # 1. Load the daily customer rollup and root-cause mart from MS SQL Server
    daily_df = pd.read_sql(
        "SELECT * FROM dbo.fct_daily_customer_accuracy ORDER BY customer_id, event_date;",
        engine,
    )
    root_df = pd.read_sql(
        "SELECT * FROM dbo.fct_error_root_causes;",
        engine,
    )

    daily_df["event_date"] = pd.to_datetime(daily_df["event_date"])
    root_df["event_date"] = pd.to_datetime(root_df["event_date"])

    # 2. Compute 7-day rolling baseline and z-score on error rate (1 - accuracy_rate)
    daily_df["error_rate"] = 1.0 - daily_df["accuracy_rate"]
    daily_df = daily_df.sort_values(["customer_id", "event_date"]).reset_index(drop=True)

    rolling = (
        daily_df.groupby("customer_id")["error_rate"]
        .rolling(window=7, min_periods=3)
        .agg(["mean", "std"])
        .reset_index(level=0, drop=True)
    )

    daily_df["rolling_mean_7d"] = rolling["mean"].round(4)
    daily_df["rolling_std_7d"] = rolling["std"].fillna(0).round(4)

    # Flag anomalies where error_rate spikes > 2.0 standard deviations above baseline and >= 5%
    daily_df["z_score"] = np.where(
        daily_df["rolling_std_7d"] > 0,
        (daily_df["error_rate"] - daily_df["rolling_mean_7d"]) / daily_df["rolling_std_7d"],
        0.0,
    ).round(2)

    daily_df["is_anomaly"] = (
        (daily_df["z_score"] >= 2.0) & (daily_df["error_rate"] >= 0.05)
    ).astype(int)

    # 3. Export lightweight Parquet snapshots for the Streamlit portal
    daily_out = os.path.join(OUT_DIR, "daily_customer_accuracy.parquet")
    root_out = os.path.join(OUT_DIR, "error_root_causes.parquet")

    daily_df.to_parquet(daily_out, index=False)
    root_df.to_parquet(root_out, index=False)

    print(f"Exported {len(daily_df):,} rows -> {daily_out}")
    print(f"Exported {len(root_df):,} rows -> {root_out}")

    # 4. Print summary of detected anomalies
    anomalies = daily_df[daily_df["is_anomaly"] == 1].sort_values(
        "error_rate", ascending=False
    )
    print(f"\nDetected {len(anomalies)} customer-day anomalies (z >= 2.0 & error_rate >= 5%).")
    print("\n--- Top 10 Detected Anomalies ---")
    cols = [
        "event_date",
        "customer_id",
        "total_requests",
        "fn_fragmentation_count",
        "fp_collision_count",
        "accuracy_rate",
        "z_score",
    ]
    print(anomalies[cols].head(10).to_string(index=False))


if __name__ == "__main__":
    main()