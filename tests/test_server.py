import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from planbrief.blocks import parse
from planbrief.server import Store, make_handler, url_for


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(parse("# Doc\n\n## 方案\n\n换成 FTS5。\n"))
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.store, "plan.md"))
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def get(self, path):
        return urllib.request.urlopen(self.base + path, timeout=5)

    def test_a_note_that_did_not_reattach_is_not_deleted_by_the_next_save(self):
        import tempfile
        from pathlib import Path as P
        from planbrief.server import Store, _sha

        with tempfile.TemporaryDirectory() as where:
            saved = P(where) / "notes.json"
            saved.write_text(json.dumps({"source": "p.md",
                                         "notes": {"paragraph-1-1": {"sha": "oldsha",
                                                                     "notes": ["这句要改"]}}}),
                             encoding="utf-8")
            store = Store(parse("## 一\n\n换掉了的句子。\n"), saved, "p.md")
            self.assertEqual(store.orphans[0]["notes"], ["这句要改"])
            store.add(store.blocks[-1].id, "新意见")
            again = json.loads(saved.read_text(encoding="utf-8"))
            self.assertEqual(again["orphans"][0]["notes"], ["这句要改"])
            self.assertEqual(again["notes"]["paragraph-1-1"]["notes"], ["新意见"])
            # put the old sentence back: the kept note lines up again
            back = Store(parse("## 一\n\n换掉了的句子。\n"), saved, "p.md")
            self.assertEqual(back.orphans[0]["notes"], ["这句要改"])
            saved.write_text(json.dumps({"source": "p.md",
                                         "notes": {"paragraph-1-1": {
                                             "sha": _sha("换掉了的句子。"), "notes": ["这句要改"]}}}),
                             encoding="utf-8")
            restored = Store(parse("## 一\n\n换掉了的句子。\n"), saved, "p.md")
            self.assertEqual(restored.by_id["paragraph-1-1"].notes, ["这句要改"])
            self.assertEqual(restored.orphans, [])

    def test_the_page_counts_the_blocks_that_take_a_note(self):
        body = self.get("/").read().decode()
        self.assertIn("可留意见", body)
        self.assertNotIn("data.blocks.length} 段", body)

    def test_a_delete_from_a_stale_tab_does_not_remove_the_wrong_note(self):
        block_id = self.store.blocks[-1].id
        self.store.add(block_id, "第一条")
        self.store.add(block_id, "第二条")
        request = urllib.request.Request(self.base + "/api/notes",
                                         data=json.dumps({"block": block_id, "index": 1, "text": "第一条"}).encode(),
                                         headers={"Content-Type": "application/json"}, method="DELETE")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 409)
        self.assertEqual(self.store.blocks[-1].notes, ["第一条", "第二条"])

    def test_the_dialog_can_copy_the_brief(self):
        body = self.get("/").read().decode()
        self.assertIn('id="copy"', body)
        self.assertIn("navigator.clipboard", body)
        self.assertIn("execCommand", body)

    def test_a_note_can_be_deleted(self):
        block_id = self.store.blocks[-1].id
        self.store.add(block_id, "写错了")
        self.store.add(block_id, "这句留着")
        request = urllib.request.Request(self.base + "/api/notes",
                                         data=json.dumps({"block": block_id, "index": 0}).encode(),
                                         headers={"Content-Type": "application/json"}, method="DELETE")
        data = json.loads(urllib.request.urlopen(request, timeout=5).read())
        block = [b for b in data["blocks"] if b["id"] == block_id][0]
        self.assertEqual(block["notes"], ["这句留着"])

    def test_deleting_an_index_that_is_not_there_is_a_400(self):
        block_id = self.store.blocks[-1].id
        request = urllib.request.Request(self.base + "/api/notes",
                                         data=json.dumps({"block": block_id, "index": 9}).encode(),
                                         headers={"Content-Type": "application/json"}, method="DELETE")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)

    def test_the_page_offers_a_delete_button_per_note(self):
        body = self.get("/").read().decode()
        self.assertIn('class="drop"', body)
        self.assertIn('method: "DELETE"', body)

    def test_the_page_clears_a_box_once_its_note_is_saved(self):
        body = self.get("/").read().decode()
        self.assertIn("CSS.escape(blockId)", body)
        self.assertIn("if (box) box.value =", body)

    def test_the_page_says_when_a_draft_is_not_in_the_brief(self):
        body = self.get("/").read().decode()
        self.assertIn('id="dirty"', body)
        self.assertIn("不会出现在反馈里", body)

    def test_a_corrupt_notes_file_is_reported_not_ignored(self):
        from pathlib import Path as _Path
        import tempfile
        saved = _Path(tempfile.mkdtemp()) / "notes.json"
        saved.write_text("{oops", encoding="utf-8")
        store = Store(parse("# Doc\n\ntext\n"), saved, source="a.md")
        self.assertIn("不是合法 JSON", store.load_error)
        self.assertIn("notes.json", store.load_error)

    def test_a_save_leaves_no_scratch_file_behind(self):
        from pathlib import Path as _Path
        import tempfile
        saved = _Path(tempfile.mkdtemp()) / "notes.json"
        store = Store(parse("# Doc\n\ntext\n"), saved, source="a.md")
        store.add(store.blocks[-1].id, "先量再换")
        self.assertEqual([p.name for p in saved.parent.iterdir()], ["notes.json"])
        self.assertIn("先量再换", saved.read_text())

    def test_the_same_note_twice_is_stored_once(self):
        block_id = self.store.blocks[-1].id
        self.assertTrue(self.store.add(block_id, "先量再换"))
        self.assertTrue(self.store.add(block_id, "先量再换"))
        self.assertEqual(self.store.blocks[-1].notes, ["先量再换"])

    def test_a_note_does_not_land_on_a_paragraph_that_changed(self):
        from pathlib import Path as _Path
        import tempfile
        saved = _Path(tempfile.mkdtemp()) / "notes.json"
        first = Store(parse("# Doc\n\n## 方案\n\n换成 FTS5。\n"), saved, source="a.md")
        first.add(first.blocks[-1].id, "先量再换")
        second = Store(parse("# Doc\n\n## 方案\n\n换成 Elasticsearch。\n"), saved, source="a.md")
        own = [block for block in second.blocks if block.kind == "paragraph"][0]
        self.assertEqual(own.notes, [])
        self.assertIn("1 条笔记没有贴回来", second.load_error)

    def test_the_page_keeps_unsaved_notes_across_a_redraw(self):
        body = self.get("/").read().decode()
        self.assertIn("function drafts()", body)
        self.assertIn("kept[box.dataset.id]", body)

    def test_saved_notes_carry_the_plan_they_belong_to(self):
        from pathlib import Path as _Path
        import tempfile
        saved = _Path(tempfile.mkdtemp()) / "notes.json"
        store = Store(parse("# Doc\n\ntext\n"), saved, source="a.md")
        store.add(store.blocks[-1].id, "先量再换")
        data = json.loads(saved.read_text())
        self.assertEqual(data["source"], "a.md")
        self.assertIn("sha", data["notes"][store.blocks[-1].id])

    def test_notes_saved_on_another_plan_say_so(self):
        from pathlib import Path as _Path
        import tempfile
        saved = _Path(tempfile.mkdtemp()) / "notes.json"
        first = Store(parse("# Doc\n\ntext\n"), saved, source="a.md")
        first.add(first.blocks[-1].id, "先量再换")
        second = Store(parse("# Doc\n\ntext\n"), saved, source="b.md")
        self.assertIn("a.md", second.load_error)
        self.assertIn("b.md", second.load_error)

    def test_a_save_path_that_cannot_be_written_still_takes_the_note(self):
        from pathlib import Path as _Path
        import tempfile
        broken = _Path(tempfile.mkdtemp()) / "notes" / "x.json"
        store = Store(parse("# Doc\n\ntext\n"), broken)
        store.path = _Path("/no/such/dir/notes.json")
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store, "p.md"))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{httpd.server_address[1]}"
            block_id = json.loads(urllib.request.urlopen(base + "/api/plan", timeout=5).read())["blocks"][-1]["id"]
            request = urllib.request.Request(base + "/api/notes",
                                             data=json.dumps({"block": block_id, "text": "留一句"}).encode(),
                                             headers={"Content-Type": "application/json"})
            data = json.loads(urllib.request.urlopen(request, timeout=5).read())
            self.assertIn("没能存到", data["warning"])
            block = [b for b in data["blocks"] if b["id"] == block_id][0]
            self.assertEqual(block["notes"], ["留一句"])
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_a_json_array_body_is_a_400_not_a_dropped_connection(self):
        request = urllib.request.Request(self.base + "/api/notes", data=b"[]",
                                         headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)
        self.assertIn("JSON object", json.loads(caught.exception.read())["error"])

    def test_the_page_carries_the_ids_the_api_uses(self):
        body = self.get("/").read().decode()
        self.assertIn("/api/plan", body)
        self.assertIn("/api/brief", body)

    def test_the_plan_lists_blocks_with_notes(self):
        data = json.loads(self.get("/api/plan").read())
        self.assertEqual(data["source"], "plan.md")
        self.assertTrue(data["blocks"])
        self.assertIn("notes", data["blocks"][0])

    def test_a_note_is_stored_on_its_block(self):
        block_id = json.loads(self.get("/api/plan").read())["blocks"][-1]["id"]
        request = urllib.request.Request(self.base + "/api/notes",
                                         data=json.dumps({"block": block_id, "text": "分词怎么办"}).encode(),
                                         headers={"Content-Type": "application/json"})
        data = json.loads(urllib.request.urlopen(request, timeout=5).read())
        block = [b for b in data["blocks"] if b["id"] == block_id][0]
        self.assertEqual(block["notes"], ["分词怎么办"])

    def test_a_note_without_its_block_is_refused(self):
        request = urllib.request.Request(self.base + "/api/notes",
                                         data=json.dumps({"text": "无主意见"}).encode(),
                                         headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)

    def test_an_unknown_block_is_a_404(self):
        request = urllib.request.Request(self.base + "/api/notes",
                                         data=json.dumps({"block": "nope-1", "text": "x"}).encode(),
                                         headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 404)

    def test_the_brief_is_markdown_of_the_notes(self):
        block_id = json.loads(self.get("/api/plan").read())["blocks"][-1]["id"]
        request = urllib.request.Request(self.base + "/api/notes",
                                         data=json.dumps({"block": block_id, "text": "先量再换"}).encode(),
                                         headers={"Content-Type": "application/json"})
        urllib.request.urlopen(request, timeout=5).read()
        text = self.get("/api/brief").read().decode()
        self.assertIn("- 先量再换", text)

    def test_unknown_paths_are_json_404(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get("/nope")
        self.assertEqual(caught.exception.code, 404)
        self.assertIn("error", json.loads(caught.exception.read()))

    def test_a_wildcard_host_gets_a_url_a_browser_can_open(self):
        self.assertEqual(url_for("0.0.0.0", 8766), "http://127.0.0.1:8766/")
        self.assertEqual(url_for("192.168.1.5", 9000), "http://192.168.1.5:9000/")
