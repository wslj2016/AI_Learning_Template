from __future__ import annotations

import shutil

from learning.cli import main


def _setup(tmp_path, repo_root):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    return tmp_path


def test_scenario_a_japanese_40_minutes(tmp_path, repo_root, capsys):
    root = _setup(tmp_path, repo_root)
    assert main(["checkin", "--date", "2026-08-30", "--slots", "evening:40:u", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["plan", "--date", "2026-08-30", "--mode", "standard", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "PLAN" in out
    assert "japanese" in out
    plan_item_id = None
    for line in out.splitlines():
        if "japanese" in line and "[" in line:
            plan_item_id = None  # plan 输出不含 plan_item_id；从 plan-show 取
            break
    # 从 plan-show 取第一个 plan_item_id
    assert main(["plan-show", "--date", "2026-08-30", "--root", str(root)]) == 0
    show = capsys.readouterr().out
    lines = [l for l in show.splitlines() if l.strip() and l.strip()[0].isdigit()]
    assert lines
    plan_item_id = lines[0].split("plan_item=")[1].strip()
    assert main(["study", "start", plan_item_id, "--date", "2026-08-30", "--root", str(root)]) == 0
    start = capsys.readouterr().out
    assert "SESSION:" in start
    session_id = start.split("SESSION: ")[1].split()[0]
    assert main(
        ["study", "complete", plan_item_id, "--session", session_id, "--result", "incorrect", "--grade", "1", "--date", "2026-08-30", "--root", str(root)]
    ) == 0
    out = capsys.readouterr().out
    assert "Task completed" in out
    assert main(["study", "result", session_id, "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "Review:" in out
    assert main(["progress", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "Overall Progress" in out
    assert "Completed:" in out


def test_scenario_b_labview_60_minutes(tmp_path, repo_root, capsys):
    root = _setup(tmp_path, repo_root)
    assert main(["checkin", "--date", "2026-08-30", "--slots", "evening:60:c", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["plan", "--date", "2026-08-30", "--mode", "deep", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "labview" in out
    assert main(["today", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "# Today" in out
