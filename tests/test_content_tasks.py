from __future__ import annotations

import shutil
from pathlib import Path

from learning.content import ContentLoader, ContentValidator


def test_task_item_mapping(repo_root):
    index = ContentLoader(repo_root).load()
    for task in index.tasks:
        assert task.items, f"task {task.task_id} resolves to no items"
        assert len(task.items) == len(task.item_slugs)
        assert task.event_type in {
            "review_completed",
            "test_completed",
            "skill_practice_completed",
        }
        assert task.instructions
        assert task.self_contained


def test_task_event_type_matches_domain(repo_root):
    index = ContentLoader(repo_root).load()
    for task in index.tasks:
        if task.domain == "labview":
            assert task.event_type == "skill_practice_completed" or task.kind == "concept_recall"
        if task.kind in ("reading_comprehension", "listening_comprehension", "choose_usage"):
            assert task.event_type == "test_completed"


def test_invalid_item_reference_rejected(tmp_path):
    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    tasks_file = tmp_path / "content/japanese/tasks.yaml"
    text = tasks_file.read_text(encoding="utf-8")
    text = text.replace("item_slugs:\n      - vocab-kaizen", "item_slugs:\n      - vocab-ghost", 1)
    tasks_file.write_text(text, encoding="utf-8", newline="\n")
    index = ContentLoader(tmp_path).load()
    diagnostics = ContentValidator().validate(index)
    assert any("references unknown items: ['vocab-ghost']" in d for d in diagnostics)


def test_non_self_contained_task_rejected(tmp_path):
    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    tasks_file = tmp_path / "content/japanese/tasks.yaml"
    text = tasks_file.read_text(encoding="utf-8")
    text = text.replace("self_contained: true", "self_contained: false", 1)
    tasks_file.write_text(text, encoding="utf-8", newline="\n")
    index = ContentLoader(tmp_path).load()
    diagnostics = ContentValidator().validate(index)
    assert any("must be self_contained" in d for d in diagnostics)
