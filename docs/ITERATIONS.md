# planbrief 迭代记录

每天五个窗口（08:00 / 12:30 / 13:30 / 18:30 / 21:30）各一条，除非当天已有 5 条。

## 2026-11-28 #0 scaffold

- **改了什么**：`blocks.py`（markdown → 可点选的块，id 带章节序号）、`brief.py`（意见 → markdown 反馈）、`server.py`（`/`、`/api/plan`、`/api/notes`、`/api/brief`，默认 127.0.0.1:8766）、`cli.py`（`--brief` / `--save` / `--serve` 默认）、页面 `static/index.html`（逐段留意见、⌘Enter 保存、底部看反馈）；22 个测试。
- **为什么**：周调研换项目——`backnotprop/plannotator` 是把计划/代码/讨论装进一个大工作区的产品，我们要的只是「agent 动手前，把 plan.md 逐段看一遍、留三句意见、拿回给 agent」这一小段。
- **验证**：`python -m unittest discover -s tests -t .` 22 个全过；本地起服务手点保存与反馈按钮。

## 2026-11-28 #1 列表里的续行被拆成了另一个块

- **改了什么**：`parse()` 在列表块里遇到缩进行（续行）时并入当前列表块，不再另起 paragraph；新增 1 条用例（`- 第一点` + `  继续说明` + `- 第二点` 必须是一块）。
- **为什么**：拿真实风格的 plan 试出来的——`- 第一点\n  继续说明` 被解析成 `list "- 第一点"` + `paragraph "  继续说明"`：意见会落在半句话上，反馈里的引文也只剩半句；agent 写的计划里换行折行很常见。
- **验证**：23 个测试全过（HEAD 22）；上面那份 plan 现在是一个 list 块，`继续说明` 与 `第二点` 都在里面。

## 2026-11-29 #1 POST 一个 JSON 数组，连接直接被掐断

- **改了什么**：`/api/notes` 解析出不是对象的 body（比如 `[]`）时回 400 + `the body must be a JSON object: {"block": …, "text": …}`；新增 1 条用例。
- **为什么**：真跑出来的——`curl -d '[]'` 得到 `RemoteDisconnected`，服务端栈里是 `AttributeError: 'list' object has no attribute 'get'`：**请求方看不到任何话，只看到连接断了**，而这只是 body 形状不对。
- **验证**：24 个测试全过（HEAD 23）；同样的请求现在回 400 和那句说明，页面/CLI 不受影响。
