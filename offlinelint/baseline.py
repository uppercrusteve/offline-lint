"""基线：把历史欠账冻起来，只让新欠账拦人（否则老仓库第一条命令就红）。"""

from __future__ import annotations

import json
from pathlib import Path

BASELINE_NAME = ".offline-lint.baseline.json"
VERSION = 1


def load(path: Path) -> dict[str, int]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    items = data.get("frozen") if isinstance(data, dict) else None
    if not isinstance(items, dict):
        return {}
    return {str(k): int(v) for k, v in items.items()}


def save(path: Path, fingerprints: list[str]) -> None:
    counts: dict[str, int] = {}
    for fp in fingerprints:
        counts[fp] = counts.get(fp, 0) + 1
    path.write_text(
        json.dumps({"version": VERSION, "frozen": counts}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )


def split(findings: list, baseline: dict[str, int]) -> tuple[list, list]:
    """按指纹计数核对：基线里冻结了 n 次，前 n 次同指纹视为已知。返回 (新, 已知)。"""
    from .engine import Finding

    budget = dict(baseline)
    fresh: list[Finding] = []
    known: list[Finding] = []
    for f in findings:
        fp = f.fingerprint
        if budget.get(fp, 0) > 0:
            budget[fp] -= 1
            known.append(f)
        else:
            fresh.append(f)
    return fresh, known
