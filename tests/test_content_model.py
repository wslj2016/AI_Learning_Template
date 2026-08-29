from __future__ import annotations

import shutil

import pytest

from learning.content import ContentLoader, ContentValidator, ContentValidationError


CURRICULUM_OK = """\
curriculum_id: demo-japanese
domain: japanese
goal: 测试目标
title: 测试课程
version: 1
prerequisites: []
completion_criteria:
  - 完成测试
modules:
  - module_id: m1
    title: 模块一
    objective: 目标一
    order: 1
    prerequisite_modules: []
    items: []
"""


def _write(root, rel, content):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def _content_dir(tmp_path, curriculum=CURRICULUM_OK):
    _write(tmp_path, "content/japanese/curriculum.yaml", curriculum)
    return tmp_path


def test_two_curricula_loaded(repo_root):
    index = ContentLoader(repo_root).load()
    assert len(index.curricula) == 2
    ids = {c.curriculum_id for c in index.curricula}
    assert ids == {"jlpt-n2-japanese", "labview-core"}


def test_module_ordering_and_prerequisites(repo_root):
    index = ContentLoader(repo_root).load()
    for curriculum in index.curricula:
        orders = [m.order for m in curriculum.modules]
        assert sorted(orders) == list(range(1, len(orders) + 1))
        by_id = {m.module_id: m for m in curriculum.modules}
        for module in curriculum.modules:
            for prereq in module.prerequisite_modules:
                assert prereq in by_id
                assert by_id[prereq].order < module.order


def test_curriculum_version_validated(tmp_path):
    bad = CURRICULUM_OK.replace("version: 1", "version: 0")
    root = _content_dir(tmp_path, bad)
    index = ContentLoader(root).load()
    diagnostics = ContentValidator().validate(index)
    assert any("version must be a positive integer" in d for d in diagnostics)


def test_duplicate_module_order_rejected(tmp_path):
    bad = CURRICULUM_OK.replace(
        "    order: 1",
        "    order: 1\n    prerequisite_modules: []\n    items: []\n  - module_id: m2\n    title: 模块二\n    objective: 目标二\n    order: 1",
        1,
    )
    root = _content_dir(tmp_path, bad)
    index = ContentLoader(root).load()
    diagnostics = ContentValidator().validate(index)
    assert any("duplicate module order" in d for d in diagnostics)


def test_missing_prerequisite_module_rejected(tmp_path):
    bad = CURRICULUM_OK.replace("prerequisite_modules: []", "prerequisite_modules: [ghost]", 1)
    root = _content_dir(tmp_path, bad)
    index = ContentLoader(root).load()
    diagnostics = ContentValidator().validate(index)
    assert any("prerequisite 'ghost' does not exist" in d for d in diagnostics)


def test_missing_completion_criteria_rejected(tmp_path):
    bad = CURRICULUM_OK.replace("completion_criteria:\n  - 完成测试\n", "")
    root = _content_dir(tmp_path, bad)
    index = ContentLoader(root).load()
    diagnostics = ContentValidator().validate(index)
    assert any("no completion_criteria" in d for d in diagnostics)
