"""Phase 2.11: deterministic JSON for machine-readable commands."""

from __future__ import annotations

import json
import shutil

from learning.cli import main


def _copy_content(repo_root, tmp_path):
    shutil.copytree(repo_root / "content", tmp_path / "content")


def _json(argv):
    from io import StringIO
    import contextlib

    buffer = StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(argv)
    return code, buffer.getvalue()


def test_json_commands_stable(repo_root, tmp_path):
    _copy_content(repo_root, tmp_path)
    commands = [
        ["doctor", "--json", "--root", str(tmp_path)],
        ["progress-stats", "--json", "--date", "2026-08-30", "--root", str(tmp_path)],
        ["content-stats", "--json", "--root", str(tmp_path)],
        ["content-stats", "--json", "--quality", "--root", str(tmp_path)],
        ["validate-runtime", "--json", "--root", str(tmp_path)],
        ["validate-self-contained-runtime", "--json", "--root", str(tmp_path)],
        ["validate-progress", "--json", "--date", "2026-08-30", "--root", str(tmp_path)],
        ["validate-content", "--json", "--root", str(tmp_path)],
        ["integrity", "--json", "--rebuild", "--versions", "--root", str(tmp_path)],
    ]
    first_outputs = {}
    for command in commands:
        code, output = _json(command)
        assert code == 0, command
        data = json.loads(output)  # 必须是合法且结构稳定的 JSON
        assert isinstance(data, dict), command
        first_outputs[tuple(command)] = output
    # 确定性：同一命令再次运行输出一致
    for command in commands:
        _, second = _json(command)
        assert second == first_outputs[tuple(command)], command


def test_validation_json_on_failure(repo_root, tmp_path):
    _copy_content(repo_root, tmp_path)
    bad = tmp_path / "content/labview/practices/practice-simple-vi.yaml"
    text = bad.read_text(encoding="utf-8")
    text = text.replace("skill_id:\n  - vi-basics\n", "")
    bad.write_text(text, encoding="utf-8", newline="\n")
    code, output = _json(["validate-runtime", "--json", "--root", str(tmp_path)])
    assert code == 2
    data = json.loads(output)
    assert data["ok"] is False
    assert data["diagnostics"]
