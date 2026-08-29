from __future__ import annotations

import shutil
from pathlib import Path

from learning.content import ContentLoader, ContentValidator


def test_no_circular_prerequisites(repo_root):
    index = ContentLoader(repo_root).load()
    diagnostics = ContentValidator().validate(index)
    assert not [d for d in diagnostics if "circular prerequisite" in d]


def test_circular_prerequisite_detected(tmp_path):
    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    curriculum = tmp_path / "content/japanese/curriculum.yaml"
    text = curriculum.read_text(encoding="utf-8")
    text = text.replace(
        "    prerequisite_modules: [jp-vocabulary-core]",
        "    prerequisite_modules: [jp-grammar-core]",
        1,
    )
    curriculum.write_text(text, encoding="utf-8", newline="\n")
    index = ContentLoader(tmp_path).load()
    diagnostics = ContentValidator().validate(index)
    assert any("circular prerequisite detected" in d for d in diagnostics)


def test_all_items_reachable_and_referenced(repo_root):
    index = ContentLoader(repo_root).load()
    module_items = {
        item.slug for c in index.curricula for m in c.modules for item in m.items
    }
    task_items = {slug for t in index.tasks for slug in t.item_slugs}
    assert set(index.items_by_slug) == module_items
    assert set(index.items_by_slug) == task_items


def test_domain_appropriate_depth_fields(repo_root):
    """Japanese 与 LabVIEW 的深度字段按领域不同，不强制同一套字段。"""
    index = ContentLoader(repo_root).load()
    for item in index.items.values():
        if item.item_type == "grammar":
            assert "formation" in item.content
        if item.item_type == "concept":
            assert "formation" not in item.content
            assert item.content.get("why_it_matters")
        if item.item_type == "listening":
            assert item.content.get("transcript_only") is True


def test_every_task_executable(repo_root):
    index = ContentLoader(repo_root).load()
    for task in index.tasks:
        assert task.items, f"{task.task_id} has no items"
        assert len(task.items) == len(task.item_slugs), f"{task.task_id} unresolved refs"
        assert task.instructions
        assert task.self_contained
        assert task.event_type in {
            "review_completed",
            "test_completed",
            "skill_practice_completed",
        }
