import unittest

from planbrief import brief
from planbrief.blocks import parse


class BriefTests(unittest.TestCase):
    def test_a_multi_line_note_stays_one_list_item(self):
        blocks = parse("## 一\n\n一段。\n")
        blocks[-1].notes.append("先补测试\n再改实现")
        text = brief.render(blocks, "")
        self.assertIn("- 先补测试\n  再改实现", text)

    def test_a_note_on_a_rule_does_not_quote_an_empty_line(self):
        blocks = parse("## A\n\n---\n")
        rule = [block for block in blocks if block.kind == "rule"][0]
        rule.notes.append("分隔线不对劲")
        text = brief.render(blocks, "")
        self.assertIn("- 分隔线不对劲", text)
        self.assertNotIn("> \n", text)

    def test_a_long_quote_is_marked_as_cut(self):
        blocks = parse("# P\n\n" + "这" * 200 + "\n")
        target = [b for b in blocks if b.kind == "paragraph"][0]
        target.notes.append("太长")
        text = brief.render(blocks, "")
        quote = [line for line in text.splitlines() if line.startswith("> ")][0]
        self.assertTrue(quote.endswith("…"))
        self.assertEqual(len(quote), 2 + 160 + 1)  # "> " + 160 chars + "…"

    def test_the_count_is_notes_not_blocks(self):
        blocks = parse("# Doc\n\n一段正文。\n")
        target = [block for block in blocks if block.kind == "paragraph"][0]
        target.notes.extend(["第一句", "第二句"])
        text = brief.render(blocks, "")
        self.assertIn("共 2 处意见，落在 1 段上", text)

    def test_no_notes_says_so(self):
        text = brief.render(parse("# A\n\ntext\n"))
        self.assertIn("没有意见", text)

    def test_a_note_keeps_its_section_and_quote(self):
        blocks = parse("# Doc\n\n## 方案\n\n换成 FTS5。\n")
        target = [block for block in blocks if block.kind == "paragraph"][0]
        target.notes.append("中文分词怎么办？")
        text = brief.render(blocks, "plan.md")
        self.assertIn("共 1 处意见", text)
        self.assertIn("「方案」", text)
        self.assertIn("换成 FTS5。", text)
        self.assertIn("- 中文分词怎么办？", text)

    def test_a_header_note_is_not_quoted_twice(self):
        blocks = parse("## 方案\n\n## 风险\n")
        head = blocks[0]
        head.notes.append("标题不对")
        text = brief.render(blocks, "")
        self.assertIn("- 标题不对", text)
        self.assertEqual(text.count("> 方案"), 1)
