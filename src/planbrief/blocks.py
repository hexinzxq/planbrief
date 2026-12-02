"""Turn a plan document into addressable blocks.

A plan is read paragraph by paragraph, and a note has to land on one of them:
numbering the lines would move under every edit, so blocks carry a stable id
built from where they sit in the document (section number + block number).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
FENCE = re.compile(r"^\s*(```|~~~)")
QUOTE = re.compile(r"^\s*>\s?")
RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")


@dataclass
class Block:
    id: str
    kind: str                     # heading, paragraph, list, code, quote, rule
    text: str
    section: str = ""             # the nearest heading above it
    level: int = 0                # heading level, 0 otherwise
    notes: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        if self.kind == "heading":
            return f"H{self.level} {self.text}"
        if not self.text.strip():
            # a horizontal rule has no words: `splitlines()[0]` on "" is an
            # IndexError, and the page offers a note box on every block.
            return "（分隔线）"
        first = self.text.splitlines()[0].strip()
        return first if len(first) <= 60 else first[:57] + "…"


def _flush(buffer: list[str], kind: str, out: list[Block], section: str) -> None:
    text = "\n".join(buffer).strip("\n")
    if text.strip():
        out.append(Block(id="", kind=kind, text=text, section=section))
    buffer.clear()


def parse(markdown: str) -> list[Block]:
    blocks: list[Block] = []
    buffer: list[str] = []
    kind = ""
    section = ""
    fence = ""

    def close() -> None:
        nonlocal kind
        if buffer:
            _flush(buffer, kind or "paragraph", blocks, section)
        kind = ""

    for raw in markdown.splitlines():
        line = raw.rstrip("\n")
        if fence:
            buffer.append(line)
            if FENCE.match(line) and line.strip().startswith(fence):
                fence = ""
                close()
            continue
        opened = FENCE.match(line)
        if opened:
            close()
            fence = opened.group(1)
            kind = "code"
            buffer.append(line)
            continue
        heading = HEADING.match(line)
        if heading:
            close()
            section = heading.group(2).strip()
            blocks.append(Block(id="", kind="heading", text=section,
                                section=section, level=len(heading.group(1))))
            continue
        if RULE.match(line):
            close()
            blocks.append(Block(id="", kind="rule", text="", section=section))
            continue
        if QUOTE.match(line):
            if kind != "quote":
                close()
                kind = "quote"
            buffer.append(line)
            continue
        if BULLET.match(line):
            if kind != "list":
                close()
                kind = "list"
            buffer.append(line)
            continue
        # A wrapped list item continues on an indented line. Treating it as a new
        # paragraph split one point into two blocks, so a note landed on "  继续
        # 说明" alone and the brief quoted a fragment.
        if kind == "list" and line[:1].isspace():
            buffer.append(line)
            continue
        if not line.strip():
            close()
            continue
        if kind != "paragraph":
            close()
            kind = "paragraph"
        buffer.append(line)
    close()
    if fence:
        # an unclosed fence is still a code block: the file is a plan, not a program
        pass
    # Two sections can both start with a paragraph: a plain kind-1 id would point
    # a note at whichever one happened to come first. Section ordinal keeps them
    # apart and is still short enough to read in a URL.
    section_no = 0
    counters: dict[tuple[int, str], int] = {}
    for block in blocks:
        if block.kind == "heading":
            section_no += 1
        key = (section_no, block.kind)
        counters[key] = counters.get(key, 0) + 1
        block.id = f"{block.kind}-{section_no}-{counters[key]}"
    return blocks
