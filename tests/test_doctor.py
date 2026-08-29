from __future__ import annotations

import shutil

from learning.cli import main


def test_doctor_healthy(repo_root, tmp_path, capsys):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    assert main(["doctor", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Overall: HEALTHY" in out
    assert "Content" in out
    assert "Tasks" in out


def test_doctor_degraded_on_bad_content(repo_root, tmp_path, capsys):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    bad = tmp_path / "content/japanese/grammar/grammar-monono.yaml"
    text = bad.read_text(encoding="utf-8")
    text = text.replace("formation: ", "removed: ")
    bad.write_text(text, encoding="utf-8", newline="\n")
    assert main(["doctor", "--root", str(tmp_path)]) == 2  # 数据一致性错误 → exit 2
    out = capsys.readouterr().out
    assert "Overall: DEGRADED" in out
