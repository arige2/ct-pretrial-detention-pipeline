from alert_rules import new_alerts, stay_key


def rec(identifier="A1", admitted="2026-10-01", stuck=True, day="2026-11-05"):
    return {"identifier": identifier, "admission_date": admitted,
            "is_stuck_on_low_bond": stuck, "snapshot_date": day}


def test_stay_key_joins_person_and_admission():
    assert stay_key(rec()) == "A1|2026-10-01"


def test_not_stuck_raises_nothing():
    assert new_alerts([rec(stuck=False)], set()) == []


def test_first_stuck_day_raises_one_alert():
    assert len(new_alerts([rec()], set())) == 1


def test_same_stay_alerts_only_once_across_days():
    seen = set()
    first = new_alerts([rec(day="2026-11-05")], seen)
    second = new_alerts([rec(day="2026-11-06")], seen)
    assert len(first) == 1 and second == []


def test_new_admission_for_same_person_alerts_again():
    seen = set()
    new_alerts([rec(admitted="2026-01-01")], seen)
    assert len(new_alerts([rec(admitted="2026-10-01")], seen)) == 1


def test_missing_flag_is_treated_as_not_stuck():
    assert new_alerts([{"identifier": "A1", "admission_date": "2026-10-01"}], set()) == []
