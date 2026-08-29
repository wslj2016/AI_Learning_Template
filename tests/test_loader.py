from __future__ import annotations

from pathlib import Path

import pytest

from learning.store import LoadError


FIXTURES = Path(__file__).parent / "fixtures"


def _write(root: Path, rel: str, content: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


VALID_REVIEW = """\
event_id: 00000000-0000-4000-8000-000000000001
event_type: review_completed
schema_version: 1
timestamp: 2026-08-29T08:00:00+08:00
device_id: work-pc
subject: japanese
item_id: 00000000-0000-4000-8000-000000000101
result: success
payload:
  mode: quiz
  correct: true
  grade: 4
"""


def test_load_fixture_history():
    from learning.store import EventLoader

    events = EventLoader(FIXTURES).load_all()
    assert len(events) == 8


def test_malformed_filename(root, loader):
    _write(root, "history/reviews/not-a-valid-name.yaml", VALID_REVIEW)
    with pytest.raises(LoadError) as exc:
        loader.load_all()
    assert "malformed filename" in "\n".join(exc.value.diagnostics)


def test_invalid_yaml(root, loader):
    _write(root, "history/reviews/2026-08-29_080000_work-pc_00000000.yaml", ":: ::\nbad")
    with pytest.raises(LoadError) as exc:
        loader.load_all()
    assert "invalid YAML" in "\n".join(exc.value.diagnostics)


def test_missing_event_id(root, loader):
    content = VALID_REVIEW.replace("event_id: 00000000-0000-4000-8000-000000000001\n", "")
    _write(root, "history/reviews/2026-08-29_080000_work-pc_00000000.yaml", content)
    with pytest.raises(LoadError) as exc:
        loader.load_all()
    assert "invalid event" in "\n".join(exc.value.diagnostics)


def test_unsupported_schema_version(root, loader):
    _write(
        root,
        "history/reviews/2026-08-29_080000_work-pc_00000000.yaml",
        VALID_REVIEW.replace("schema_version: 1", "schema_version: 2"),
    )
    with pytest.raises(LoadError) as exc:
        loader.load_all()
    assert "unsupported schema_version" in "\n".join(exc.value.diagnostics)


def test_duplicate_event_id_across_files(root, loader):
    _write(root, "history/reviews/2026-08-29_080000_work-pc_00000000.yaml", VALID_REVIEW)
    _write(
        root,
        "history/reviews/2026-08-29_090000_work-pc_00000000.yaml",
        VALID_REVIEW.replace("08:00:00", "09:00:00").replace("_080000_", "_090000_"),
    )
    with pytest.raises(LoadError) as exc:
        loader.load_all()
    assert "duplicate event_id" in "\n".join(exc.value.diagnostics)


def test_filename_content_mismatch(root, loader):
    _write(root, "history/reviews/2026-08-29_080000_work-pc_11111111.yaml", VALID_REVIEW)
    with pytest.raises(LoadError) as exc:
        loader.load_all()
    assert "filename/content mismatch" in "\n".join(exc.value.diagnostics)


def test_event_in_wrong_directory(root, loader):
    _write(root, "history/tests/2026-08-29_080000_work-pc_00000000.yaml", VALID_REVIEW)
    with pytest.raises(LoadError) as exc:
        loader.load_all()
    assert "wrong directory" in "\n".join(exc.value.diagnostics)
