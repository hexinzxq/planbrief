"""The point of the tool: a short brief an agent can act on."""
from __future__ import annotations

from .blocks import Block


def render(blocks: list[Block], source: str = "") -> str:
    noted = [block for block in blocks if block.notes]
    lines = ["# Plan feedback"]
    if source:
        lines.append(f"\n来源：`{source}`")
    if not noted:
        lines.append("\n没有意见。")
        return "\n".join(lines) + "\n"
    total = sum(len(block.notes) for block in noted)
    lines.append(f"\n共 {total} 处意见，落在 {len(noted)} 段上。\n")
    for block in noted:
        where = f"「{block.section}」" if block.section and block.kind != "heading" else ""
        lines.append(f"## {where}{block.label}")
        lines.append("")
        lines.append(f"> {block.text.splitlines()[0][:160]}")
        lines.append("")
        for note in block.notes:
            lines.append(f"- {note}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
