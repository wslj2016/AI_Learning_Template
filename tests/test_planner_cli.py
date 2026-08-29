from __future__ import annotations

import shutil

from learning.cli import main


def _setup(tmp_path, repo_root):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    return tmp_path


def test_checkin_and_plan_cli(tmp_path, repo_root, capsys):
    root = _setup(tmp_path, repo_root)
    assert main(["checkin", "--date", "2026-08-30", "--slots", "lunch:20:c,evening:60:u", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "CHECKIN" in out

    assert main(["plan", "--date", "2026-08-30", "--mode", "standard", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "PLAN" in out
    assert "items=" in out

    assert main(["plan-show", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "# Plan 2026-08-30" in out

    assert main(["plan-explain", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "strategy" in out


def test_plan_replan_cli(tmp_path, repo_root, capsys):
    root = _setup(tmp_path, repo_root)
    main(["checkin", "--date", "2026-08-30", "--slots", "evening:60:c", "--root", str(root)])
    capsys.readouterr()
    main(["plan", "--date", "2026-08-30", "--mode", "standard", "--root", str(root)])
    capsys.readouterr()
    assert main(["plan-replan", "--date", "2026-08-30", "--reason", "overtime", "--remaining-min", "20", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "REPLAN" in out


def test_plan_requires_checkin(tmp_path, repo_root, capsys):
    root = _setup(tmp_path, repo_root)
    assert main(["plan", "--date", "2026-08-30", "--mode", "standard", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "no check-in" in err
