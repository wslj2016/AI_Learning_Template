from __future__ import annotations

import shutil
from pathlib import Path

from learning.content import ContentLoader, ContentValidator


def test_core_curriculum_executable_without_external_materials(tmp_path):
    """删除 content/external 后，两个 Core Curriculum 仍可验证、加载并执行任务。"""
    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    shutil.rmtree(tmp_path / "content/external")

    index = ContentLoader(tmp_path).load()
    diagnostics = ContentValidator().validate(index)
    assert diagnostics == []
    assert index.external_materials == []

    for curriculum in index.curricula:
        assert curriculum.modules
        for module in curriculum.modules:
            assert module.items, f"module {module.module_id} has no items"
    for task in index.tasks:
        assert task.items
        assert task.self_contained
        assert task.instructions


def test_loader_external_exclusion_flag(repo_root):
    index = ContentLoader(repo_root).load(include_external=False)
    assert index.external_materials == []
    diagnostics = ContentValidator().validate(index)
    assert diagnostics == []
    assert len(index.items) == 178
    assert len(index.tasks) == 21


def test_external_materials_are_optional_metadata(repo_root):
    index = ContentLoader(repo_root).load()
    assert index.external_materials
    task_slugs = {slug for task in index.tasks for slug in task.item_slugs}
    # 外部材料是独立对象，不被任何核心任务引用。
    for material in index.external_materials:
        assert material.ref or material.material_type
    assert not any(slug in task_slugs for material in index.external_materials for slug in [material.material_id])
