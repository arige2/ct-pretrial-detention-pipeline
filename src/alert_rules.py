"""Pure alert logic (no Kafka), so it can be unit-tested."""


def stay_key(record: dict) -> str:
    """One pretrial stay = one person + one admission date."""
    return f"{record['identifier']}|{record['admission_date']}"


def new_alerts(records, already_alerted: set) -> list:
    """Return the records that should raise an alert now.

    A stay raises an alert the first time it is seen as stuck on a low bond.
    `already_alerted` is updated in place, so the same stay never alerts twice.
    """
    alerts = []
    for record in records:
        if not record.get("is_stuck_on_low_bond"):
            continue
        key = stay_key(record)
        if key in already_alerted:
            continue
        already_alerted.add(key)
        alerts.append(record)
    return alerts
