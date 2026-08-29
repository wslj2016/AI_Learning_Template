"""Phase 2.11: CLI exit code contract (0/1/2/3)."""

from __future__ import annotations

import shutil

from learning.cli import main


def _copy_content(repo_root, tmp_path):
    shutil.copytree(repo_root / "content", tmp_path / "content")


def test_exit_0_success(repo_root, tmp_path, capsys):
    _copy_content(repo_root, tmp_path)
    assert main(["doctor", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["integrity", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["validate-content", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["validate-runtime", "--root", str(tmp_path)]) == 0
    capsys.readouterr()


def test_exit_1_user_error(repo_root, tmp_path, capsys):
    _copy_content(repo_root, tmp_path)
    assert main(["study", "start", "bogus", "--date", "2026-08-30", "--root", str(tmp_path)]) == 1
    capsys.readouterr()
    assert main(["plan", "--date", "2026-08-30", "--root", str(tmp_path)]) == 1
    capsys.readouterr()


def test_exit_2_data_error(repo_root, tmp_path, capsys):
    _copy_content(repo_root, tmp_path)
    bad = tmp_path / "content/japanese/grammar/grammar-monono.yaml"
    text = bad.read_text(encoding="utf-8")
    text = text.replace("formation: ", "removed: ")
    bad.write_text(text, encoding="utf-8", newline="\n")
    assert main(["validate-content", "--root", str(tmp_path)]) == 2
    capsys.readouterr()
    assert main(["doctor", "--root", str(tmp_path)]) == 2
    capsys.readouterr()
