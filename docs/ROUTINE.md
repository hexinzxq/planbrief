# 每日迭代怎么走

1. `cd /Users/xin/Documents/deepseek-harness/default-workspace/planbrief`，`git status` 确认干净。
2. 找一个**真跑出来的**毛刺：读自己的页面/CLI 输出、拿一份真实 plan.md 试、看报错文案。不要为了凑数改 README 措辞。
3. 改小一点：一次一条，能一句话说清「原来怎样、现在怎样」。
4. `python -m unittest discover -s tests -t .` 全绿；页面改动跑一下自己的页面。
5. `docs/ITERATIONS.md` 记一条：改了什么 / 为什么（证据）/ 验证结果。
6. `git -c user.name=hexinzxq -c user.email=hexinzxq@users.noreply.github.com push origin main`，`gh run list -R hexinzxq/planbrief --limit 1` 确认 CI 绿。
7. 汇报三行：改了什么 / 为什么 / 验证结果。
