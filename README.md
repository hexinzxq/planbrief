# planbrief

把 agent 写的那份 plan.md 变成一页可逐段留意见的稿子，再把意见收成一段能直接贴回给 agent 的反馈。

对标 [backnotprop/plannotator](https://github.com/backnotprop/plannotator)（15k★，TypeScript）：那是把计划、代码、团队讨论都装进一个工作区、还要跟 agent 双向联动的产品；**这个只做「审一份计划」这一件事**——单文件 markdown 进，一个本地单页出，笔记存在本机，不登录、不上传、不接模型、不连 agent。

## 它解决什么

agent 写完计划、你回一句「可以，开始吧」——三小时后发现它把你的「先别动数据表」理解成了「先建一张新表」。

`planbrief` 让这件事在动手前停下来 5 分钟：每段都能留一句意见，最后得到一段带原句引用的反馈，直接贴给 agent，它知道你说的是哪一段。

## 快速开始

```sh
pip install -e .

planbrief plan.md            # 本地页面，默认 http://127.0.0.1:8766/
planbrief plan.md --save notes.json   # 意见存盘，下次接着审
planbrief plan.md --brief    # 不开口服务器，直接打印反馈
```

退出码：`0` 正常，`2` 读不了 / 用法不对。

## 页面里有什么

- 段落、列表、代码块、引用分成可点选的块（标题不参与，标题只是分隔）
- 每块下面一个输入框，⌘/Ctrl+Enter 保存；保存后块内显示之前的意见
- 底部「看反馈 / 复制」按钮给出与 `--brief` 一样的 markdown

## 反馈长什么样

```markdown
# Plan feedback

来源：`plan.md`

共 2 处意见。

## 「方案」换成 FTS5。

> 换成 FTS5，保留 LIKE 做兜底。

- 中文分词怎么办？先确认 sqlite 的 tokenizer。
```

## 设计取舍

- **零依赖**：stdlib 的 `json` + `http.server`，拿到就能跑；装依赖的摩擦力会把「顺手审一下」变成「下次吧」。
- **只读计划**：不改你的 markdown 文件；意见存在内存 + 可选的 `--save` 文件里。
- **id 带章节序号**：两个章节都以一段正文开头时，`paragraph-1` 会指错段；id 是 `paragraph-<节号>-<序号>`，改后面的文字只要不动结构，笔记还认得自己的位置（改了结构就要重新审，这是诚实的）。
- **不做跟 agent 的联动**：那是 plannotator 的地盘；这里只负责产出那段文字，贴到哪里由你决定。

## 测试

```sh
python -m unittest discover -s tests -t .
```

## 待办

- `--watch`：plan.md 被 agent 改写后页面自动重载，并标出「你上次审过哪几段」
- 意见按严重程度分档（「必须改 / 建议」），反馈里分开列
- 把「拒绝这段」做成一个按钮，生成 `请重写第 N 段：…` 的一句话
