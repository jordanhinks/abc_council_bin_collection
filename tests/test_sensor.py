from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from homeassistant.helpers import event
from homeassistant.util import dt
from custom_components.abc_council_bin_collection.sensor import BinCollectionSensor


def make_sensor(dates):
    name = "Domestic Collections"
    coordinator = SimpleNamespace(address="test", data={name: dates})
    return BinCollectionSensor(coordinator, name)


@pytest.mark.parametrize(
    "dates, expected",
    [
        (["2025-01-01", "2025-01-15"], "2025-01-15"),
        (["2025-01-22", "2025-01-01", "2025-01-15"], "2025-01-15"),
        (["2025-01-15", "2025-01-10"], "2025-01-10"),
        (["2025-01-01", "2025-01-09"], None),
        (["No collection scheduled"], None),
        ([], None),
    ],
)
def test_next_collection(monkeypatch, dates, expected):
    monkeypatch.setattr(dt, "now", lambda: datetime(2025, 1, 10))
    sensor = make_sensor(dates.copy())

    assert sensor.state == expected
    assert sensor.extra_state_attributes["all_dates"] == dates


@pytest.mark.asyncio
async def test_local_midnight_updates_state_without_new_data(monkeypatch):
    now = datetime(2025, 1, 10, 23, 59, tzinfo=timezone(timedelta(hours=1)))
    monkeypatch.setattr(dt, "now", lambda: now)
    track = Mock()
    monkeypatch.setattr(event, "async_track_time_change", track)
    sensor = make_sensor(["2025-01-10", "2025-01-15"])
    sensor.hass = Mock()
    sensor.coordinator.async_add_listener = Mock()
    sensor.async_on_remove = Mock()
    sensor.async_write_ha_state = Mock()

    await sensor.async_added_to_hass()
    assert sensor.state == "2025-01-10"
    track.assert_called_once()
    assert track.call_args.kwargs == {"hour": 0, "minute": 0, "second": 0}
    sensor.async_on_remove.assert_any_call(track.return_value)

    now += timedelta(minutes=1)
    await track.call_args.args[1](now)
    sensor.async_write_ha_state.assert_called_once_with()
    assert sensor.state == "2025-01-15"
