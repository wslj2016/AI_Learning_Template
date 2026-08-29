from __future__ import annotations

import shutil
from pathlib import Path

from learning.content import ContentLoader
from learning.study.validation import RuntimeValidator


def test_all_tasks_runtime_executable(repo_root):
    content = ContentLoader(repo_root).load()
    diagnostics = RuntimeValidator(content).validate()
    assert diagnostics == []
    total, problems = RuntimeValidator(content).summary()
    assert total == 21
    assert problems == 0


def test_skill_task_without_skill_id_fails(repo_root, tmp_path):
    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    practice = tmp_path / "content/labview/practices/practice-simple-vi.yaml"
    text = practice.read_text(encoding="utf-8")
    text = text.replace("skill_id:\n  - vi-basics\n", "")
    practice.write_text(text, encoding="utf-8", newline="\n")
    content = ContentLoader(tmp_path).load()
    diagnostics = RuntimeValidator(content).validate()
    assert any("must resolve skill_id" in d for d in diagnostics)


def test_bad_event_mapping_fails(repo_root, tmp_path):
    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    tasks = tmp_path / "content/japanese/tasks.yaml"
    text = tasks.read_text(encoding="utf-8")
    text = text.replace("    event_type: test_completed\n    instructions:\n      - 完成每个语法条目", "    event_type: skill_practice_completed\n    instructions:\n      - 完成每个语法条目", 1)
    tasks.write_text(text, encoding="utf-8", newline="\n")
    content = ContentLoader(tmp_path).load()
    diagnostics = RuntimeValidator(content).validate()
    assert any("cannot contain knowledge item" in d for d in diagnostics)
