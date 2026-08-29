from __future__ import annotations

from learning.content import ContentLoader, ContentStats


def test_quality_report_deterministic(repo_root):
    index = ContentLoader(repo_root).load()
    first = ContentStats.compute_quality(index)
    second = ContentStats.compute_quality(index)
    assert first == second
    assert ContentStats.quality_to_yaml(index) == ContentStats.quality_to_yaml(index)


def test_quality_report_counts(repo_root):
    index = ContentLoader(repo_root).load()
    quality = ContentStats.compute_quality(index)
    assert quality["item_count"] == 178
    assert quality["task_count"] == 21
    assert quality["coverage"] == 1.0
    assert quality["orphan_item_count"] == 0
    assert quality["unreferenced_item_count"] == 0
    assert quality["unresolved_reference_count"] == 0
    assert quality["missing_required_field_count"] == 0
    assert quality["weak_content_count"] == 0
    assert quality["external_dependency_count"] == 0
    assert quality["task_executable_count"] == 21
    assert quality["task_executable_problems"] == 0
    assert "japanese" in quality["domain_breakdown"]
    assert "labview" in quality["domain_breakdown"]
    assert quality["domain_breakdown"]["japanese"]["vocabulary"]["count"] == 64
    assert quality["domain_breakdown"]["labview"]["practice"]["count"] == 11
