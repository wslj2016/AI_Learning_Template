from __future__ import annotations

import shutil

from learning.cli import main


def test_progress_cli_empty_state(tmp_path, repo_root, capsys):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    assert main(["progress", "--date", "2026-08-30", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "No learning history yet" in out
    assert main(["summary", "--days", "7", "--date", "2026-08-30", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "No learning history yet" in out
    assert main(["validate-progress", "--date", "2026-08-30", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "PROGRESS OK" in out


def test_progress_cli_after_learning(tmp_path, repo_root, capsys):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    assert main(["checkin", "--date", "2026-08-30", "--slots", "evening:60:c", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["plan", "--date", "2026-08-30", "--mode", "standard", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    show = main_capture(["plan-show", "--date", "2026-08-30", "--root", str(tmp_path)])
    plan_line = next(line for line in show.splitlines() if "plan_item=" in line)
    plan_item_id = plan_line.split("plan_item=")[1].strip()
    start = main_capture(["study", "start", plan_item_id, "--date", "2026-08-30", "--root", str(tmp_path)])
    session_id = start.split("SESSION: ")[1].split()[0]
    assert main(
        ["study", "complete", plan_item_id, "--session", session_id, "--result", "incorrect",
         "--grade", "1", "--date", "2026-08-30", "--root", str(tmp_path)]
    ) == 0
    capsys.readouterr()
    assert main(["progress", "--domain", "japanese", "--date", "2026-08-30", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "started: 1" in out
    assert main(["progress", "--date", "2026-08-30", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Overall Progress" in out
    assert main(["summary", "--days", "7", "--date", "2026-08-30", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Tasks Completed: 1" in out


def main_capture(argv):
    from io import StringIO
    import contextlib

    buffer = StringIO()
    with contextlib.redirect_stdout(buffer):
        main(argv)
    return buffer.getvalue()
