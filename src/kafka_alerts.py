"""Watch the snapshot topic and raise an alert the first time a stay is stuck on a low bond."""
import csv
import json
from pathlib import Path

from confluent_kafka import Consumer, Producer

from alert_rules import new_alerts

IN_TOPIC = "pretrial.snapshots"
OUT_TOPIC = "pretrial.alerts"
ALERT_FILE = Path("data/alerts/low_bond_alerts.csv")
FIELDS = ["snapshot_date", "identifier", "admission_date", "days_held",
          "bond_amount_usd", "offense_description", "offense_level", "facility"]
IDLE_SECONDS_TO_STOP = 15


def main() -> None:
    consumer = Consumer({
        "bootstrap.servers": "localhost:9092",
        "group.id": "low-bond-alerts",
        "auto.offset.reset": "earliest",
    })
    producer = Producer({"bootstrap.servers": "localhost:9092"})
    consumer.subscribe([IN_TOPIC])
    ALERT_FILE.parent.mkdir(parents=True, exist_ok=True)
    new_file = not ALERT_FILE.exists()
    alerted: set = set()
    idle, read, raised = 0, 0, 0

    with ALERT_FILE.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        while idle < IDLE_SECONDS_TO_STOP:
            msg = consumer.poll(1.0)
            if msg is None:
                idle += 1
                continue
            if msg.error():
                print("Kafka error:", msg.error())
                continue
            idle = 0
            read += 1
            record = json.loads(msg.value())
            for alert in new_alerts([record], alerted):
                raised += 1
                producer.produce(OUT_TOPIC, key=alert["identifier"], value=json.dumps(alert))
                writer.writerow(alert)
                print(f"ALERT {alert['snapshot_date']} {alert['facility']}: "
                      f"{alert['days_held']} days on ${alert['bond_amount_usd']:,} bond "
                      f"({alert['offense_level']}: {alert['offense_description']})")
        producer.flush()
    consumer.close()
    print(f"\nRead {read:,} snapshots, raised {raised:,} alerts -> {ALERT_FILE}")


if __name__ == "__main__":
    main()
