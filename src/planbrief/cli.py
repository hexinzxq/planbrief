"""planbrief: read a plan, leave notes on it, hand back a short brief."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import brief
from .blocks import parse
from .server import Store, serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="planbrief",
        description="Review a plan block by block and hand back a short brief.")
    parser.add_argument("plan", nargs="?", help="the plan, as markdown")
    parser.add_argument("--brief", action="store_true", help="print the brief and exit")
    parser.add_argument("--save", metavar="FILE", help="keep notes in FILE between runs")
    parser.add_argument("--serve", action="store_true", help="open the review page (default)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args(argv)
    if not args.plan:
        print("planbrief: give me a plan file — markdown, one file", file=sys.stderr)
        return 2
    # --brief prints and exits, --serve blocks on a page: asking for both used to
    # print the brief and drop the page request on the floor.
    if args.brief and args.serve:
        print("planbrief: --brief prints the feedback and exits, --serve opens the page; pick one",
              file=sys.stderr)
        return 2
    if not 0 <= args.port <= 65535:
        print("planbrief: --port must be between 0 and 65535 (0 picks a free one)", file=sys.stderr)
        return 2
    path = Path(args.plan)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        print(f"planbrief: cannot read {path}: {error.strerror or error}", file=sys.stderr)
        return 2
    blocks = parse(text)
    if not blocks:
        print(f"planbrief: {path} has no headings, paragraphs or lists — is it empty?", file=sys.stderr)
        return 2
    store = Store(blocks, Path(args.save) if args.save else None, source=args.plan)
    if store.load_error:
        print(f"planbrief: {store.load_error}", file=sys.stderr)
    if args.brief:
        print(brief.render(store.blocks, str(path)), end="")
        return 0
    try:
        serve(store, str(path), args.host, args.port)
    except (OSError, OverflowError) as error:
        print(f"planbrief: cannot listen on {args.host}:{args.port} — "
              f"{getattr(error, 'strerror', None) or error}. Pass --port to pick another.",
              file=sys.stderr)
        return 2
    return 0
