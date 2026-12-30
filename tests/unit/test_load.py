import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from tech_trends.load import is_complete, read_complete_days

FIXTURES = Path(__file__).parents[1] / "fixtures" / "phase0"


def test_day_is_complete_24_hours_after_it_ended() -> None:
    day = date(2026, 12, 28)
    complete_from = datetime(2026, 12, 30, tzinfo=UTC)

    assert is_complete(day, complete_from)
    assert not is_complete(day, complete_from - timedelta(seconds=1))


def test_unfinished_days_are_dropped_from_a_real_response() -> None:
    # Saved on Wednesday 30 December. Thursday to Saturday had not happened yet, and
    # Tuesday had ended less than 24 hours before.
    weeks = json.loads((FIXTURES / "large_history_p1.json").read_text(encoding="utf-8"))
    fetched_at = datetime(2026, 12, 30, 18, 29, tzinfo=UTC)

    days = dict(read_complete_days(weeks, fetched_at))

    assert max(days) == date(2026, 12, 28)
    assert days[date(2026, 12, 27)] == 30
    assert days[date(2026, 12, 28)] == 25
    assert days[date(2026, 12, 26)] == 65
    assert len(days) == 29 * 7 + 2
