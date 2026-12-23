"""规则表与扫描。

四条规则都冲着同一件事：一个仓库声称「自包含」，实际却要靠别人的服务才看得见东西。
命中即报，不做「大概算不算」的判断。
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {
    ".git",
    ".hg",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
}
MAX_FILE = 1024 * 1024  # 单文件超过 1MB 不看，二进制居多

TEXT_EXT = {".md", ".markdown", ".html", ".htm", ".svg", ".txt", ".rst", ".css"}
SCRIPT_EXT = {".py", ".sh", ".bash", ".js", ".mjs", ".cjs", ".ts", ".ps1", ".rb"}

RENDERERS = (
    "mermaid.ink",
    "kroki.io",
    "kroki",
    "plantuml.com",
    "websequencediagrams.com",
    "quickchart.io",
    "mermaid.live",
    "mermaid.live/edit",
    "excalidraw.com",
    "diagrams.net",
    "app.diagrams.net",
    "carbon.now.sh",
)
NET = (
    r"\bcurl\b",
    r"\bwget\b",
    r"requests\.(?:get|post|put|delete|head)\b",
    r"\bhttpx\.",
    r"\burllib\.request\b",
    r"\bfetch\s*\(",
    r"\baxios\.",
    r"\bInvoke-WebRequest\b",
    r"https?://[^\s\"'<>)]+",
)
ABS_PATH = (
    r"\b[A-Za-z]:[\\/](?:[^\s\"'<>|)]+)",  # Windows 盘符
    r"(?<![\w/])/(?:Users|home|mnt|opt)/[^\s\"'<>|)]+",  # POSIX 家目录
)


@dataclass(frozen=True)
class Rule:
    code: str
    level: str  # error | warn
    exts: frozenset
    rx: re.Pattern
    message: str
    group: int = 0  # 取哪个捕获组当证据（0 = 整段命中）


def _rx(parts, flags=0) -> re.Pattern:
    return re.compile("|".join(parts), flags)


RULES = (
    Rule(
        "O101",
        "error",
        frozenset({".md", ".markdown", ".rst"}),
        re.compile(r"^[ \t]*`{3,}[ \t]*mermaid\b[^\n]*", re.M),
        "Mermaid 图块（换了渲染器就走样）",
    ),
    Rule(
        "O102",
        "error",
        frozenset(TEXT_EXT),
        _rx(rf"{re.escape(u)}(?:[^\s\"'<>)]*)" for u in RENDERERS),
        "外部渲染器依赖",
    ),
    Rule(
        "O103",
        "warn",
        frozenset(SCRIPT_EXT),
        _rx(NET),
        "脚本含网络调用（离线/鉴权/限速都要交代）",
    ),
    Rule("O104", "warn", frozenset(TEXT_EXT), _rx(ABS_PATH), "疑似本机绝对路径"),
)


@dataclass
class Finding:
    code: str
    level: str
    path: str
    line: int
    snippet: str
    message: str

    @property
    def fingerprint(self) -> str:
        raw = f"{self.code}|{self.path}|{self.snippet}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]

    def as_row(self) -> str:
        return f"{self.level.upper():5} {self.code} {self.path}:{self.line} {self.message} — {self.snippet[:70]}"


def iter_files(root: Path):
    root = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            p = Path(dirpath) / name
            ext = p.suffix.lower()
            if ext not in TEXT_EXT and ext not in SCRIPT_EXT:
                continue
            try:
                if p.stat().st_size > MAX_FILE:
                    continue
            except OSError:
                continue
            yield p, ext


def scan_text(rel: str, text: str, ext: str) -> list[Finding]:
    out: list[Finding] = []
    for rule in RULES:
        if ext not in rule.exts:
            continue
        for m in rule.rx.finditer(text):
            snip = (m.group(rule.group) or m.group(0)).strip().replace("\n", " ")
            out.append(
                Finding(
                    rule.code,
                    rule.level,
                    rel,
                    text.count("\n", 0, m.start()) + 1,
                    snip,
                    rule.message,
                )
            )
    return out


def scan(root: Path) -> list[Finding]:
    root = root.resolve()
    out: list[Finding] = []
    for p, ext in iter_files(root):
        try:
            text = p.read_bytes().decode("utf-8", errors="replace")
        except OSError:
            continue
        out.extend(scan_text(p.relative_to(root).as_posix(), text, ext))
    return out
