# planbrief 迭代记录

每天五个窗口（08:00 / 12:30 / 13:30 / 18:30 / 21:30）各一条，除非当天已有 5 条。

## 2026-11-28 #0 scaffold

- **改了什么**：`blocks.py`（markdown → 可点选的块，id 带章节序号）、`brief.py`（意见 → markdown 反馈）、`server.py`（`/`、`/api/plan`、`/api/notes`、`/api/brief`，默认 127.0.0.1:8766）、`cli.py`（`--brief` / `--save` / `--serve` 默认）、页面 `static/index.html`（逐段留意见、⌘Enter 保存、底部看反馈）；22 个测试。
- **为什么**：周调研换项目——`backnotprop/plannotator` 是把计划/代码/讨论装进一个大工作区的产品，我们要的只是「agent 动手前，把 plan.md 逐段看一遍、留三句意见、拿回给 agent」这一小段。
- **验证**：`python -m unittest discover -s tests -t .` 22 个全过；本地起服务手点保存与反馈按钮。
