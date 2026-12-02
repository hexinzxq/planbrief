import unittest

from planbrief.blocks import parse


PLAN = """# 换个搜索后端

## 背景

现在的搜索是 LIKE 全表扫，10 万行要 800ms。

- 用户抱怨慢
- 老板要求 100ms

## 方案

换成 FTS5，保留 LIKE 做兜底。

```sql
CREATE VIRTUAL TABLE search USING fts5(body);
```

> 先不动索引定义。

## 风险

1. 中文分词要额外处理
2. 旧数据要回填
"""


class ParseTests(unittest.TestCase):
    def test_a_rule_has_a_label_even_with_no_text(self):
        rules = [block for block in parse("## A\n\n---\n") if block.kind == "rule"]
        self.assertEqual(rules[0].label, "（分隔线）")

    def test_an_indented_line_continues_its_list_item(self):
        blocks = parse("## 方案\n\n- 第一点\n  继续说明\n- 第二点\n")
        lists = [block for block in blocks if block.kind == "list"]
        self.assertEqual(len(lists), 1)
        self.assertIn("继续说明", lists[0].text)
        self.assertIn("第二点", lists[0].text)

    def test_headings_become_blocks_with_levels(self):
        blocks = parse("# A\n\n## B\n\ntext\n")
        heads = [block for block in blocks if block.kind == "heading"]
        self.assertEqual([(h.text, h.level) for h in heads], [("A", 1), ("B", 2)])

    def test_a_code_fence_is_one_block(self):
        blocks = parse(PLAN)
        code = [block for block in blocks if block.kind == "code"]
        self.assertEqual(len(code), 1)
        self.assertIn("fts5", code[0].text)
        self.assertEqual(code[0].section, "方案")

    def test_a_list_stays_together(self):
        blocks = parse(PLAN)
        lists = [block for block in blocks if block.kind == "list"]
        self.assertEqual(len(lists), 2)
        self.assertIn("用户抱怨慢", lists[0].text)
        self.assertIn("旧数据要回填", lists[1].text)

    def test_ids_are_unique_and_stable_in_a_section(self):
        blocks = parse(PLAN)
        ids = [block.id for block in blocks]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(block.id for block in blocks))

    def test_an_unclosed_fence_is_still_code(self):
        blocks = parse("## A\n\n```sh\necho hi\n")
        code = [block for block in blocks if block.kind == "code"]
        self.assertEqual(len(code), 1)
        self.assertIn("echo hi", code[0].text)

    def test_blank_lines_do_not_make_empty_blocks(self):
        blocks = parse("# A\n\n\n\n## B\n")
        self.assertEqual([b.kind for b in blocks], ["heading", "heading"])
