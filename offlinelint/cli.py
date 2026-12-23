"""CLI。

0  干净，或剩下的都在基线里
1  有新的错误（--strict 时新的告警也算）
2  用错（目录不存在、基线坏了）
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import baseline as bl
from .engine import scan


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="offlinelint", description="开源前查外部依赖与本机路径"
    )
    ap.add_argument("path")
    ap.add_argument(
        "--baseline", help="基线文件位置，默认 <path>/.offline-lint.baseline.json"
    )
    ap.add_argument(
        "--update-baseline", action="store_true", help="把当前全部命中写进基线"
    )
    ap.add_argument("--strict", action="store_true", help="新告警也算失败")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.path)
    if not root.is_dir():
        print(f"不是目录: {args.path}", file=sys.stderr)
        return 2

    bpath = Path(args.baseline) if args.baseline else root / bl.BASELINE_NAME
    findings = scan(root)

    if args.update_baseline:
        bl.save(bpath, [f.fingerprint for f in findings])
        print(f"baseline: 冻结 {len(findings)} 条 -> {bpath.name}")
        return 0

    fresh, known = bl.split(findings, bl.load(bpath))
    bad = [f for f in fresh if f.level == "error"]
    warn = [f for f in fresh if f.level == "warn"]
    failed = bool(bad) or (args.strict and bool(warn))

    if args.json:
        print(
            json.dumps(
                {
                    "total": len(findings),
                    "known": len(known),
                    "fresh": len(fresh),
                    "errors": len(bad),
                    "warns": len(warn),
                    "failed": failed,
                    "findings": [
                        f.__dict__ | {"fingerprint": f.fingerprint} for f in fresh
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if failed else 0

    for f in fresh:
        print(f.as_row())
    print(
        f"--- 命中 {len(findings)} / 基线内 {len(known)} / 新 {len(fresh)} "
        f"(错误 {len(bad)}, 告警 {len(warn)})"
    )
    if fresh and not bpath.is_file():
        print("提示: 老仓库可先 --update-baseline 冻结历史欠账，只拦新增。")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
