"""Shared fixtures.

Each test gets its own graph backed by its own throwaway SQLite file
(via pytest's tmp_path), so tests never see each other's checkpoint state
-- no manual cleanup, no thread_id collisions to worry about.
"""

import pytest

from app.graph import build_graph, get_checkpointer


@pytest.fixture
def graph(tmp_path):
    db_path = str(tmp_path / "checkpoints.sqlite")
    with get_checkpointer(db_path) as checkpointer:
        yield build_graph(checkpointer)


@pytest.fixture
def config():
    return {"configurable": {"thread_id": "test-thread"}}
