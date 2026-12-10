"""Build db/database.duckdb from the Kaggle CSV files in db/data."""
from pathlib import Path

import duckdb

DB_DIR = Path(__file__).parent
TABLES = ["drivers", "races", "results", "status", "lap_times"]


def build_database():
    con = duckdb.connect(str(DB_DIR / "database.duckdb"))
    for name in TABLES:
        con.execute(
            f"CREATE OR REPLACE TABLE {name} AS "
            "SELECT * FROM read_csv(?, nullstr='\\N', sample_size=-1)",
            [str(DB_DIR / "data" / f"{name}.csv")],
        )
        count = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
        print(f"{name}: {count} rows")
    con.close()


if __name__ == "__main__":
    build_database()
