import os
import pandas as pd
from sqlalchemy import create_engine, types

SERVER = r"MY-DEVICE\SQLEXPRESS"
DATABASE = "DeviceAccuracyDW"
CSV_PATH = os.path.join("data", "raw_identification_events.csv")


def main():
    conn_str = (
        f"mssql+pyodbc://@{SERVER}/{DATABASE}"
        "?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes"
    )
    engine = create_engine(conn_str, fast_executemany=True)

    df = pd.read_csv(CSV_PATH, dtype={"browser_version": str})
    df.to_sql(
        "raw_identification_events",
        engine,
        if_exists="replace",
        index=False,
        dtype={
            "browser_version": types.VARCHAR(20),
            "confidence_score": types.FLOAT(),
        },
    )
    print(f"Loaded {len(df):,} rows into {DATABASE}.dbo.raw_identification_events")


if __name__ == "__main__":
    main()