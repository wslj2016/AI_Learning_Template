"""Phase 2.11: product entry point (fresh user, no history)."""

from __future__ import annotations

import shutil

from learning.cli import main


def _fresh(repo_root, tmp_path):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    return tmp_path


def _capture(argv):
    from io import StringIO
    import contextlib

    buffer = StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(argv)
    return code, buffer.getvalue()


def test_fresh_user_empty_state_commands(repo_root, tmp_path, capsys):
    root = _fresh(repo_root, tmp_path)
    assert main(["doctor", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "Overall: HEALTHY" in out
    assert main(["progress", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "No learning history yet" in out
    assert main(["summary", "--days", "7", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "No learning history yet" in out
    assert main(["today", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "No plan" in out


def test_fresh_user_full_first_run(repo_root, tmp_path, capsys):
    root = _fresh(repo_root, tmp_path)
    assert main(["checkin", "--date", "2026-08-30", "--slots", "evening:40:u", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["plan", "--date", "2026-08-30", "--mode", "standard", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["today", "--date", "2026-08-30", "--root", str(root)]) == 0
    today = capsys.readouterr().out
    assert "japanese" in today
    assert "learning study start" in today

    code, show = _capture(["plan-show", "--date", "2026-08-30", "--root", str(root)])
    assert code == 0
    plan_line = next(line for line in show.splitlines() if "plan_item=" in line)
    plan_item_id = plan_line.split("plan_item=")[1].strip()

    code, start = _capture(["study", "start", plan_item_id, "--date", "2026-08-30", "--root", str(root)])
    assert code == 0
    assert "objective:" in start
    session_id = start.split("SESSION: ")[1].split()[0]
    assert main(
        ["study", "complete", plan_item_id, "--session", session_id, "--result", "correct",
         "--date", "2026-08-30", "--root", str(root)]
    ) == 0
    capsys.readouterr()
    assert main(["progress", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "Overall Progress" in out
    assert "Started: 1" in out
