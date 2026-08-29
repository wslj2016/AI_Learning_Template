from __future__ import annotations

import shutil

from learning.content import ContentLoader, ContentValidator


def test_repo_content_is_valid(repo_root):
    index = ContentLoader(repo_root).load()
    diagnostics = ContentValidator().validate(index)
    assert diagnostics == []
    assert len(index.items) == 178
    assert len(index.tasks) == 21


def test_every_item_referenced_by_module_and_task(repo_root):
    index = ContentLoader(repo_root).load()
    module_items = {
        item.slug for curriculum in index.curricula for module in curriculum.modules for item in module.items
    }
    task_items = {slug for task in index.tasks for slug in task.item_slugs}
    all_slugs = set(index.items_by_slug)
    assert module_items == all_slugs
    assert task_items == all_slugs


def test_japanese_grammar_has_required_depth(repo_root):
    index = ContentLoader(repo_root).load()
    for item in index.items.values():
        if item.item_type == "grammar":
            content = item.content
            assert content["pattern"]
            assert content["meaning"]
            assert content["formation"]
            assert content["usage"]
            assert content["examples"]
            assert "common_mistakes" in content


def test_labview_concepts_have_required_depth(repo_root):
    index = ContentLoader(repo_root).load()
    for item in index.items.values():
        content = item.content
        if item.item_type == "concept":
            for field in ("definition", "why_it_matters", "explanation", "example", "common_mistakes"):
                assert content.get(field), f"{item.slug} missing {field}"
        if item.item_type == "pattern":
            for field in ("pattern_name", "problem", "when_to_use", "structure", "example", "tradeoffs", "common_mistakes"):
                assert content.get(field), f"{item.slug} missing {field}"


def test_missing_required_content_rejected(tmp_path):
    from pathlib import Path

    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    bad_item = tmp_path / "content/japanese/grammar/grammar-monono.yaml"
    text = bad_item.read_text(encoding="utf-8")
    text = text.replace("formation: ", "removed: ")
    bad_item.write_text(text, encoding="utf-8", newline="\n")
    index = ContentLoader(tmp_path).load()
    diagnostics = ContentValidator().validate(index)
    assert any("grammar item missing content field 'formation'" in d for d in diagnostics)


def test_invalid_relation_rejected(tmp_path):
    from pathlib import Path

    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    bad_item = tmp_path / "content/japanese/vocab/vocab-kaizen.yaml"
    text = bad_item.read_text(encoding="utf-8")
    text = text.replace("target_slug: kanji-kai", "target_slug: ghost-item", 1)
    bad_item.write_text(text, encoding="utf-8", newline="\n")
    index = ContentLoader(tmp_path).load()
    diagnostics = ContentValidator().validate(index)
    assert any("relation target 'ghost-item' does not exist" in d for d in diagnostics)


def test_invalid_content_version_rejected(tmp_path):
    from pathlib import Path

    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    bad_item = tmp_path / "content/labview/concepts/concept-vi.yaml"
    text = bad_item.read_text(encoding="utf-8").replace("content_version: 1", "content_version: abc")
    bad_item.write_text(text, encoding="utf-8", newline="\n")
    index = ContentLoader(tmp_path).load()
    diagnostics = ContentValidator().validate(index)
    assert any("content_version must be a positive integer" in d for d in diagnostics)
