import asyncio
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from custom_components.abc_council_bin_collection import coordinator
from custom_components.abc_council_bin_collection.coordinator import BinCollectionDataUpdateCoordinator
from custom_components.abc_council_bin_collection.storage import BinCollectionStorage


class FakeStore:
    def __init__(self):
        self._saved = None

    async def async_load(self):
        return self._saved or {"events": {}}

    async def async_save(self, data):
        self._saved = data


class FakeCalendarService:
    def __init__(self):
        self.calls = []

    async def async_call(self, domain, service, data, *, blocking=False):
        self.calls.append((domain, service, data))


@pytest.mark.asyncio
async def test_calendar_event_creation(monkeypatch):
    # Minimal coordinator
    coord = BinCollectionDataUpdateCoordinator.__new__(BinCollectionDataUpdateCoordinator)
    hass = SimpleNamespace()
    hass.data = {}
    hass.config = SimpleNamespace(config_dir="/tmp")
    # Provide async_create_task and services
    calendar_service = FakeCalendarService()
    hass.services = SimpleNamespace(async_call=calendar_service.async_call)
    hass.async_create_task = lambda coro: asyncio.create_task(coro)
    coord.hass = hass
    coord.address = "12345"
    coord.url = "http://example.invalid"
    coord.create_calendar_events = True
    coord.calendar_entity = "calendar.home"
    coord.event_summaries = {"Domestic Collections": "Domestic"}

    # Inject storage with fake store
    fake_store = FakeStore()
    storage = BinCollectionStorage(hass)
    storage.store = fake_store
    coord.storage = storage

    # Prepare data to create events for
    data = {"Domestic Collections": ["2025-01-01"]}

    # Run creation directly (background scheduling is separate)
    await coord._create_calendar_events(data)

    # Ensure the calendar service was called
    assert len(calendar_service.calls) == 1
    domain, service, payload = calendar_service.calls[0]
    assert domain == "calendar"
    assert service == "create_event"
    assert payload["entity_id"] == "calendar.home"
    assert payload["start_date"] == "2025-01-01"

    # Check storage saved the event
    assert fake_store._saved is not None


@pytest.mark.asyncio
async def test_retry_failed_calendar_write_and_skip_after_restart(monkeypatch):
    monkeypatch.setattr(coordinator, "EVENT_CREATION_TIMEOUT", 0)
    started = asyncio.Event()
    release = asyncio.Event()
    attempts = 0

    async def async_call(domain, service, data, *, blocking=False):
        nonlocal attempts
        attempts += 1
        started.set()
        if blocking:
            await release.wait()
            if attempts == 1:
                raise RuntimeError("Calendar unavailable")

    coord = BinCollectionDataUpdateCoordinator.__new__(BinCollectionDataUpdateCoordinator)
    coord.hass = SimpleNamespace(services=SimpleNamespace(async_call=async_call))
    coord.calendar_entity = "calendar.home"
    coord.event_summaries = {}
    store = FakeStore()
    coord.storage = BinCollectionStorage(coord.hass)
    coord.storage.store = store
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    data = {"Domestic Collections": [tomorrow]}

    for attempt in (1, 2):
        started.clear()
        release.clear()
        task = asyncio.create_task(coord._create_calendar_events(data))
        try:
            await asyncio.wait_for(started.wait(), timeout=1)
            assert store._saved is None
            assert not coord.storage.is_event_stored(tomorrow, "Domestic Collections")
        finally:
            release.set()
            await task

        assert attempts == attempt
        assert coord.storage.is_event_stored(tomorrow, "Domestic Collections") == (attempt == 2)

    # Reload from persistent storage as on a restart.
    coord.storage = BinCollectionStorage(coord.hass)
    coord.storage.store = store
    await coord.storage.load_data()
    await coord._create_calendar_events(data)
    assert attempts == 2
