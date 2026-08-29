from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from learning.events.factory import EventFactory
from learning.projection import Projector, StateWriter
from learning.store import EventLoader, EventStore


TZ = timezone(timedelta(hours=8))
REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repo_root():
    return REPO_ROOT


@pytest.fixture
def root(tmp_path):
    return tmp_path


@pytest.fixture
def clock():
    state = {"now": datetime(2026, 8, 29, 8, 0, 0, tzinfo=TZ)}

    def _clock():
        now = state["now"]
        state["now"] = now + timedelta(seconds=5)
        return now

    return _clock


@pytest.fixture
def ids():
    counter = {"n": 0}

    def _ids():
        counter["n"] += 1
        return f"00000000-0000-4000-8000-{counter['n']:012d}"

    return _ids


@pytest.fixture
def factory(clock, ids):
    return EventFactory(device_id="work-pc", clock=clock, id_generator=ids)


@pytest.fixture
def store(root):
    return EventStore(root)


@pytest.fixture
def loader(root):
    return EventLoader(root)


@pytest.fixture
def projector():
    return Projector()


@pytest.fixture
def state_writer(root):
    return StateWriter(root / "state")
