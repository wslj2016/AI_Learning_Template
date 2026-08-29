from __future__ import annotations

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.projection import Projector, StateWriter
from learning.store import EventStore


def test_japanese_grammar_e2e_loop(repo_root, factory, tmp_path):
    index = ContentLoader(repo_root).load()
    grammar = index.items_by_slug["grammar-wake-dewa-nai"]
    vocab = index.items_by_slug["vocab-kaizen"]

    store = EventStore(tmp_path)
    events = [
        factory.create(
            EventType.TEST_COMPLETED,
            Subject.JAPANESE,
            {
                "test_id": "t-jp-grammar-01",
                "mode": "quiz",
                "score": {"total": 2, "correct": 1, "incorrect": 1, "skipped": 0},
                "attempts": [
                    {"item_id": grammar.item_id, "correct": True, "grade": 4},
                    {"item_id": grammar.item_id, "correct": False, "grade": 1},
                ],
            },
            result=Result.PARTIAL,
        ),
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "recall", "correct": True, "grade": 4},
            item_id=vocab.item_id,
            result=Result.SUCCESS,
        ),
    ]
    for event in events:
        store.append(event)

    projected = Projector().project(store.load_all())
    StateWriter(tmp_path / "state").write(projected)

    mastery_path = tmp_path / "state/japanese/mastery" / f"{grammar.item_id}.yaml"
    review_path = tmp_path / "state/japanese/reviews" / f"{grammar.item_id}.yaml"
    weakness_path = tmp_path / "state/japanese/weakness" / f"{grammar.item_id}.yaml"
    assert mastery_path.is_file()
    assert review_path.is_file()
    assert weakness_path.is_file()

    mastery = projected.files[f"state/japanese/mastery/{grammar.item_id}.yaml"]
    review = projected.files[f"state/japanese/reviews/{grammar.item_id}.yaml"]
    weakness = projected.files[f"state/japanese/weakness/{grammar.item_id}.yaml"]
    assert mastery["attempts"] == 2
    assert mastery["incorrect"] == 1
    assert review["lapses"] == 1
    assert review["state"] == "lapsed"
    assert weakness["error_count"] == 1
    assert weakness["last_error_event_id"] == events[0].event_id

    # 可追踪：State 变化可回溯到内容与事件。
    assert mastery["last_update_event_id"] == events[0].event_id
    assert vocab.item_id in projected.files[f"state/japanese/mastery/{vocab.item_id}.yaml"]["item_id"]
