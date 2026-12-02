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
        # A quote cut at 160 columns without a mark reads as the whole sentence:
        # the agent then answers a sentence the plan never ended with.
        quote = block.text.splitlines()[0] if block.text.strip() else ""
        if quote.strip():
            lines.append("")
            lines.append(f"> {quote[:160]}{'…' if len(quote) > 160 else ''}")
        lines.append("")
        for note in block.notes:
            # A note is typed in a textarea, so it can be several lines. Without
            # the indent Markdown ends the list item and the second line reads
            # as a new paragraph outside the brief.
            first, *rest = note.splitlines() or [""]
            lines.append(f"- {first}")
            lines.extend(f"  {line}" for line in rest)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
