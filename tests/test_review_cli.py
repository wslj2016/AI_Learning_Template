from __future__ import annotations

from learning.cli import main
import shutil

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.store import EventStore


def _seed(root, factory, repo_root):
    shutil.copytree(repo_root / "content", root / "content")
    store = EventStore(root)
    item_id = ContentLoader(repo_root).load().items_by_slug["vocab-kaizen"].item_id
    item = factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": True, "grade": 4},
        item_id=item_id,
        result=Result.SUCCESS,
        timestamp="2026-08-25T10:00:00+08:00",
    )
    store.append(item)
    return item, item_id


def test_review_cli_commands(root, factory, capsys, repo_root):
    _, item_id = _seed(root, factory, repo_root)

    assert main(["review-stats", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "total_reviewable_items" in out
    assert "new_count" in out

    assert main(["review-due", "--domain", "japanese", "--limit", "5", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "TOTAL:" in out

    assert main(["review-item", "vocab-kaizen", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "review_state" in out
    assert "last_review_event_id" in out
    assert "learning" in out

    assert main(["review-mistakes", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "TOTAL:" in out
