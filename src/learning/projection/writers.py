"""Atomic, deterministic state writer (docs/state-projection.md §30–§32)."""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

import yaml

from .projector import ProjectedState


class StateWriter:
    def __init__(self, state_root: Path):
        self.state_root = Path(state_root)

    def write(self, projected: ProjectedState) -> list[Path]:
        written: list[Path] = []
        for relative, data in sorted(projected.files.items()):
            # ProjectedState keys already carry the "state/" prefix.
            relative = relative.removeprefix("state/")
            target = self.state_root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            self._atomic_write(target, data)
            written.append(target)
        return written

    def _atomic_write(self, target: Path, data: dict[str, Any]) -> None:
        tmp = target.with_name(f".{target.name}.tmp-{uuid.uuid4().hex}")
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                yaml.safe_dump(
                    data,
                    fh,
                    sort_keys=True,
                    allow_unicode=True,
                    default_flow_style=False,
                )
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, target)
        finally:
            if tmp.exists():
                tmp.unlink()
