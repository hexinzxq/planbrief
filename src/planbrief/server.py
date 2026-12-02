"""Serve one plan as a page and take notes on it.

Notes live in this process and optionally on disk: nothing leaves the machine,
because the whole point of reviewing a plan before the agent runs is that the
plan is the most sensitive document you have.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import brief
from .blocks import Block

INDEX = Path(__file__).parent / "static" / "index.html"


def _sha(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def payload(blocks: list[Block], source: str, warning: str = "") -> dict:
    return {"source": source, "warning": warning,
            "blocks": [{"id": b.id, "kind": b.kind, "text": b.text,
                                          "section": b.section, "level": b.level,
                                          "label": b.label,
                                          "notes": list(b.notes)} for b in blocks]}


class Store:
    def __init__(self, blocks: list[Block], path: Path | None = None, source: str = "") -> None:
        self.blocks = blocks
        self.by_id = {block.id: block for block in blocks}
        self.path = path
        self.source = source
        self.lock = threading.Lock()
        self.save_error = ""
        self.load_error = ""
        # Notes whose block moved or vanished. They are kept so the next save
        # does not silently delete them from the file.
        self.orphans: list[dict] = []
        if path and path.exists():
            self._load(path)

    def _load(self, path: Path) -> None:
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
        except OSError as error:
            self.load_error = f"读不了笔记文件 {path.name}：{error}"
            return
        except json.JSONDecodeError as error:
            # The file is rewritten on every note: a crash mid-write leaves half
            # a JSON document, and skipping it silently loses every note.
            self.load_error = (f"笔记文件 {path.name} 不是合法 JSON（可能是写到一半断掉了）："
                               f"{error.msg} at line {error.lineno}")
            return
        if not isinstance(saved, dict):
            return
        notes = saved.get("notes") if isinstance(saved.get("notes"), dict) else saved
        came_from = saved.get("source") if isinstance(saved, dict) else None
        # The ids only say where a block sits ("paragraph-2-1"), not which plan
        # it is: notes taken on another plan line up on the same ids and quietly
        # answer sentences this plan never wrote.
        if came_from and self.source and came_from != self.source:
            self.load_error = (f"这份笔记是从 {came_from} 存下的，现在审的是 {self.source}："
                               f"段号对得上不代表是同一段，建议换个 --save")
        orphaned = saved.get("orphans") if isinstance(saved.get("orphans"), list) else []
        for entry in orphaned:
            if isinstance(entry, dict) and entry.get("notes"):
                self.orphans.append(entry)
        moved = 0
        for block_id, value in notes.items():
            block = self.by_id.get(block_id)
            if not block:
                moved += 1
                self._orphan(block_id, value)
                continue
            if isinstance(value, list):
                block.notes = [str(note) for note in value]
                continue
            if not isinstance(value, dict):
                continue
            # The id says "second section, first paragraph". Edit the plan above
            # it and a different paragraph owns that id: the note would answer a
            # sentence it was never written about, without a word.
            if value.get("sha") and value["sha"] != _sha(block.text):
                moved += 1
                self._orphan(block_id, value)
                continue
            stored = value.get("notes")
            if isinstance(stored, list):
                block.notes = [str(note) for note in stored]
        if moved and not self.load_error:
            self.load_error = (f"{moved} 条笔记没有贴回来：段落文字或位置跟存笔记时不一样了"
                               f"（它们原样留在 {path.name} 里；把那段改回去、或重跑一次就会贴回来）")
        # An orphan whose block is back with the text it had reattaches here.
        for entry in list(self.orphans):
            block = self.by_id.get(str(entry.get("id")))
            if not block or entry.get("sha") != _sha(block.text):
                continue
            block.notes = [str(note) for note in entry.get("notes") or []]
            self.orphans.remove(entry)
            moved -= 1

    def _orphan(self, block_id: str, value) -> None:
        if isinstance(value, list):
            entry = {"id": block_id, "notes": [str(note) for note in value]}
        elif isinstance(value, dict):
            entry = {"id": block_id, "sha": value.get("sha", ""),
                     "notes": [str(note) for note in value.get("notes") or []]}
        else:
            return
        if entry["notes"]:
            self.orphans.append(entry)

    def remove(self, block_id: str, index: int, text: str | None = None) -> bool:
        block = self.by_id.get(block_id)
        if not block:
            return False
        with self.lock:
            # A note with a typo otherwise follows the plan into every brief it
            # is pasted into: the only way out was hand-editing the save file.
            if not 0 <= index < len(block.notes):
                return False
            # Two tabs, one notes list: the index the other tab drew can point at
            # a different note by the time the × is clicked.
            if text is not None and block.notes[index] != text:
                raise ValueError("stale")
            block.notes.pop(index)
            self._save()
        return True

    def add(self, block_id: str, note: str) -> bool:
        block = self.by_id.get(block_id)
        note = note.strip()
        if not block or not note:
            return False
        with self.lock:
            # ⌘Enter fires twice on a slow frame and the double-click lands two
            # posts: the same sentence then sits in the brief twice.
            if note in block.notes:
                return True
            block.notes.append(note)
            self._save()
        return True

    def _save(self) -> None:
        if not self.path:
            return
        data = {"source": self.source,
                "notes": {block.id: {"sha": _sha(block.text), "notes": block.notes}
                          for block in self.blocks if block.notes}}
        if self.orphans:
            # Deleting them here was the real bug: the first note you add after
            # editing the plan above a noted paragraph wiped that note for good.
            data["orphans"] = self.orphans
        # A --save path that cannot be written used to raise inside the request
        # thread: the browser saw the connection drop and the note was gone with
        # no word. Keep the note in memory and say the file did not take it.
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Write beside the real file and swap it in: a crash halfway through a
            # truncating write leaves a corrupt notes file that the next run
            # cannot read.
            scratch = self.path.with_name(self.path.name + ".tmp")
            scratch.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(scratch, self.path)
            self.save_error = ""
        except OSError as error:
            self.save_error = f"笔记没能存到 {self.path}：{error}"
            print(f"planbrief: {self.save_error}", file=sys.stderr, flush=True)


def make_handler(store: Store, source: str):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: bytes, kind: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: dict) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                try:
                    body = INDEX.read_bytes()
                except OSError:
                    self._json(500, {"error": "the installed package has no page "
                                              "(planbrief/static/index.html) — reinstall planbrief"})
                    return
                self._send(200, body, "text/html; charset=utf-8")
                return
            if path == "/api/plan":
                self._json(200, payload(store.blocks, source, store.load_error))
                return
            if path == "/api/brief":
                text = brief.render(store.blocks, source)
                self._send(200, text.encode(), "text/markdown; charset=utf-8")
                return
            self._json(404, {"error": f"no such path: {path}"})

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/api/notes":
                self._json(404, {"error": "no such path"})
                return
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                self._json(400, {"error": "the body must be JSON"})
                return
            # `[]` parses as JSON and then blows up on `.get`, closing the
            # connection with no response: say what the body should be instead.
            if not isinstance(data, dict):
                self._json(400, {"error": "the body must be a JSON object: {\"block\": …, \"text\": …}"})
                return
            block_id = str(data.get("block") or "")
            note = str(data.get("text") or "")
            # A note with no block would be a note nobody can read again.
            if not block_id:
                self._json(400, {"error": "give the note a block id"})
                return
            if block_id not in store.by_id:
                self._json(404, {"error": f"no such block: {block_id}"})
                return
            if not note.strip():
                self._json(400, {"error": "an empty note is not a note"})
                return
            store.add(block_id, note)
            self._json(200, payload(store.blocks, source, store.save_error))

        def do_DELETE(self) -> None:
            if urlparse(self.path).path != "/api/notes":
                self._json(404, {"error": "no such path"})
                return
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                self._json(400, {"error": "the body must be JSON"})
                return
            if not isinstance(data, dict):
                self._json(400, {"error": "the body must be a JSON object: {\"block\": …, \"index\": …}"})
                return
            block_id = str(data.get("block") or "")
            index = data.get("index")
            if block_id not in store.by_id:
                self._json(404, {"error": f"no such block: {block_id}"})
                return
            if not isinstance(index, int):
                self._json(400, {"error": "give the index of the note to delete"})
                return
            try:
                removed = store.remove(block_id, index, data.get("text"))
            except ValueError:
                self._json(409, {"error": "笔记已经变了，刷新页面再删一次"})
                return
            if not removed:
                self._json(400, {"error": f"no note at index {index}"})
                return
            self._json(200, payload(store.blocks, source, store.save_error))
    return Handler


def url_for(host: str, port: int) -> str:
    shown = "127.0.0.1" if host in {"0.0.0.0", "::", ""} else host
    return f"http://{shown}:{port}/"


def serve(store: Store, source: str, host: str = "127.0.0.1", port: int = 8766) -> None:
    httpd = ThreadingHTTPServer((host, port), make_handler(store, source))
    bound = httpd.server_address[1]
    note = ("  (all interfaces — other machines use this port on this machine's address)"
            if host in {"0.0.0.0", "::", ""} else "")
    print(f"planbrief  {url_for(host, bound)}  (ctrl-c to stop){note}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
