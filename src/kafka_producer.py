"""Replay daily pretrial snapshots from DuckDB onto a Kafka topic, one day at a time."""
import argparse
import json
import time

import duckdb
from confluent_kafka import Producer

DB = "data/warehouse/ct_pretrial.duckdb"
TOPIC = "pretrial.snapshots"
COLUMNS = ["snapshot_date", "identifier", "admission_date", "days_held", "bond_amount_usd",
           "offense_description", "offense_level", "facility", "has_detainer", "is_stuck_on_low_bond"]


def to_message(row: tuple) -> dict:
    """Turn one DuckDB row into a JSON-friendly dict (dates become text)."""
    return {col: (str(val) if col.endswith("date") and val is not None else val)
            for col, val in zip(COLUMNS, row)}


def main(days: int, pause: float) -> None:
    producer = Producer({"bootstrap.servers": "localhost:9092", "enable.idempotence": True})
    with duckdb.connect(DB, read_only=True) as con:
        dates = [d for (d,) in con.execute(
            "select distinct snapshot_date from staging.stg_ct_pretrial__snapshots "
            "order by 1 desc limit ?", [days]).fetchall()][::-1]
        for day in dates:
            rows = con.execute(
                f"select {', '.join(COLUMNS)} from staging.stg_ct_pretrial__snapshots "
                "where snapshot_date = ?", [day]).fetchall()
            for row in rows:
                msg = to_message(row)
                producer.produce(TOPIC, key=msg["identifier"], value=json.dumps(msg))
                producer.poll(0)
            producer.flush()
            print(f"{day}: sent {len(rows):,} snapshots")
            time.sleep(pause)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=30, help="how many recent days to replay")
    parser.add_argument("--pause", type=float, default=1.0, help="seconds to wait between days")
    args = parser.parse_args()
    main(args.days, args.pause)
