"""Stored run replay."""

import re
from pathlib import Path

from pramaan.api.schemas import RunStatus

_RUN_ID = re.compile(r"^run_[0-9a-f]{16}$")


class ReplayStore:
    def __init__(self, root: str | Path = "data/replays") -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    def save(self, status: RunStatus) -> None:
        if status.status not in ("done", "failed"):
            return
        path = self._path(str(status.id))
        if path is None:
            return
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(status.model_dump_json(indent=2), encoding="utf-8")
        temporary.replace(path)

    def load(self, run_id: str) -> RunStatus | None:
        path = self._path(run_id, strict=False)
        if path is None or not path.exists():
            return None
        try:
            return RunStatus.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError:
            return None

    def all(self) -> tuple[RunStatus, ...]:
        results: list[RunStatus] = []
        for path in self._root.glob("run_*.json"):
            try:
                results.append(RunStatus.model_validate_json(path.read_text(encoding="utf-8")))
            except ValueError:
                continue
        return tuple(sorted(results, key=lambda status: status.as_of))

    def latest(self, symbol: str) -> RunStatus | None:
        best: RunStatus | None = None
        for path in self._root.glob("run_*.json"):
            try:
                status = RunStatus.model_validate_json(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if str(status.symbol) != symbol or status.verdict is None:
                continue
            if best is None or status.as_of > best.as_of:
                best = status
        return best

    def _path(self, run_id: str, *, strict: bool = True) -> Path | None:
        if not _RUN_ID.fullmatch(run_id):
            if strict:
                raise ValueError("invalid run id")
            return None
        return self._root / f"{run_id}.json"
