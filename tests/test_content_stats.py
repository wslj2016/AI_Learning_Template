from __future__ import annotations

from learning.content import ContentLoader, ContentStats


def test_stats_deterministic(repo_root):
    index = ContentLoader(repo_root).load()
    first = ContentStats.compute(index)
    second = ContentStats.compute(index)
    assert first == second
    assert ContentStats.to_yaml(index) == ContentStats.to_yaml(index)


def test_stats_content_counts(repo_root):
    index = ContentLoader(repo_root).load()
    stats = ContentStats.compute(index)
    assert stats["curriculum_count"] == 2
    assert stats["item_count"] == 178
    assert stats["task_count"] == 21
    assert stats["module_count"] == 17
    assert stats["items_by_domain"] == {"japanese": 133, "labview": 45}
    assert stats["orphan_item_count"] == 0
    assert stats["unreferenced_item_count"] == 0
    assert stats["unresolved_reference_count"] == 0
    assert stats["self_contained_coverage"] == 1.0
    assert stats["prerequisite_count"] > 0
    assert stats["relation_count"] > 0


def test_stats_independent_of_external_materials(repo_root):
    with_external = ContentStats.compute(ContentLoader(repo_root).load())
    without_external = ContentStats.compute(ContentLoader(repo_root).load(include_external=False))
    assert without_external["external_material_count"] == 0
    assert without_external["item_count"] == with_external["item_count"]
    assert without_external["task_count"] == with_external["task_count"]
    assert without_external["unresolved_reference_count"] == 0
