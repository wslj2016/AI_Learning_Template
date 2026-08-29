from __future__ import annotations

import shutil
from pathlib import Path

from learning.content import ContentLoader
from learning.study.validation import SelfContainedRuntimeValidator


def test_core_content_self_contained_runtime(repo_root):
    content = ContentLoader(repo_root).load()
    diagnostics = SelfContainedRuntimeValidator(content).validate()
    assert diagnostics == []


def test_forbidden_phrase_detected(repo_root, tmp_path):
    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    grammar = tmp_path / "content/japanese/grammar/grammar-monono.yaml"
    text = grammar.read_text(encoding="utf-8")
    text += "usage: 请参考教材第 20 页完成练习。\n"
    grammar.write_text(text, encoding="utf-8", newline="\n")
    content = ContentLoader(tmp_path).load()
    diagnostics = SelfContainedRuntimeValidator(content).validate()
    assert any("mandatory-external phrase" in d for d in diagnostics)


def test_missing_context_field_detected(repo_root, tmp_path):
    src = Path(__file__).parent.parent / "content"
    shutil.copytree(src, tmp_path / "content")
    practice = tmp_path / "content/labview/practices/practice-simple-vi.yaml"
    text = practice.read_text(encoding="utf-8")
    text = text.replace("completion_criteria:\n  - 前面板有两个数值控件与一个数值指示器", "completion_criteria_removed:\n  - x")
    practice.write_text(text, encoding="utf-8", newline="\n")
    content = ContentLoader(tmp_path).load()
    diagnostics = SelfContainedRuntimeValidator(content).validate()
    assert any("completion_criteria" in d for d in diagnostics)
