from __future__ import annotations

import shutil

from learning.cli import main


def test_study_start_friendly_error(repo_root, tmp_path, capsys):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    assert main(["study", "start", "bogus-plan-item", "--date", "2026-08-30", "--root", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "Cannot start study." in err
    assert "Possible reasons:" in err
    assert "learning integrity" in err
    assert "Traceback" not in err


def test_plan_without_checkin_friendly_error(repo_root, tmp_path, capsys):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    assert main(["plan", "--date", "2026-08-30", "--root", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "no check-in" in err
    assert "Traceback" not in err
