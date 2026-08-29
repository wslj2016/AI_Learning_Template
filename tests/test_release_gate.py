"""Phase 2.11 release gate: product-level journey (JP40 + LV60 + Recovery + Multi-device)."""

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


def _plan_item_id(root):
    code, show = _capture(["plan-show", "--date", "2026-08-30", "--root", str(root)])
    assert code == 0
    line = next(line for line in show.splitlines() if "plan_item=" in line)
    return line.split("plan_item=")[1].strip()


def test_release_gate_japanese_40min(repo_root, tmp_path, capsys):
    root = _fresh(repo_root, tmp_path)
    assert main(["checkin", "--date", "2026-08-30", "--slots", "evening:40:u", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["plan", "--date", "2026-08-30", "--mode", "standard", "--root", str(root)]) == 0
    capsys.readouterr()
    plan_item_id = _plan_item_id(root)
    code, start = _capture(["study", "start", plan_item_id, "--date", "2026-08-30", "--root", str(root)])
    assert code == 0
    session_id = start.split("SESSION: ")[1].split()[0]
    assert main(
        ["study", "complete", plan_item_id, "--session", session_id, "--result", "incorrect",
         "--grade", "1", "--date", "2026-08-30", "--root", str(root)]
    ) == 0
    capsys.readouterr()
    assert main(["progress", "--domain", "japanese", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "started: 1" in out
    assert main(["integrity", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["summary", "--days", "7", "--date", "2026-08-30", "--root", str(root)]) == 0
    capsys.readouterr()


def test_release_gate_labview_60min(repo_root, tmp_path, capsys):
    root = _fresh(repo_root, tmp_path)
    assert main(["checkin", "--date", "2026-08-30", "--slots", "evening:60:c", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["plan", "--date", "2026-08-30", "--mode", "deep", "--root", str(root)]) == 0
    capsys.readouterr()
    plan_item_id = _plan_item_id(root)
    code, start = _capture(["study", "start", plan_item_id, "--date", "2026-08-30", "--root", str(root)])
    assert code == 0
    session_id = start.split("SESSION: ")[1].split()[0]
    assert main(
        ["study", "complete", plan_item_id, "--session", session_id, "--result", "pass",
         "--date", "2026-08-30", "--root", str(root)]
    ) == 0
    capsys.readouterr()
    assert main(["progress", "--domain", "labview", "--date", "2026-08-30", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "total:" in out


def test_release_gate_recovery_and_multidevice(repo_root, tmp_path, capsys):
    root = _fresh(repo_root, tmp_path)
    assert main(["checkin", "--date", "2026-08-30", "--slots", "evening:40:u", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["plan", "--date", "2026-08-30", "--mode", "standard", "--root", str(root)]) == 0
    capsys.readouterr()
    plan_item_id = _plan_item_id(root)
    _capture(["study", "start", plan_item_id, "--date", "2026-08-30", "--root", str(root)])
    # 中断后：integrity / rebuild 正常
    assert main(["integrity", "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["integrity", "--rebuild", "--root", str(root)]) == 0
    capsys.readouterr()

    # Multi-device：merge(A,B) == merge(B,A)（轻量，完整覆盖见 test_multidevice_longrun）
    from learning.content import ContentLoader
    from learning.events.factory import EventFactory
    from learning.events.model import EventType, Result, Subject
    from learning.projection import Projector
    from learning.store import EventStore

    def device_events(device):
        factory = EventFactory(device_id=device)
        return [
            factory.create(
                EventType.REVIEW_COMPLETED,
                Subject.JAPANESE,
                {"mode": "quiz", "correct": True, "grade": 4},
                item_id="00000000-0000-4000-8000-000000000101",
                result=Result.SUCCESS,
                timestamp="2026-08-30T10:00:00+00:00",
            )
        ]

    a = device_events("work-pc")
    b = device_events("home-pc")

    def merged(root, events):
        store = EventStore(root)
        for event in events:
            store.append(event)
        loaded = store.load_all()
        return Projector().project(loaded).files

    assert merged(tmp_path / "ab", a + b) == merged(tmp_path / "ba", b + a)
