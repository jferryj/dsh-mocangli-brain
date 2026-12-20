# 增量迭代协议

目标：公开数据集快照出现新回答时，语料、证据链和认知模型一起更新，而不是只堆文件、让 prompt 停在旧版本。

**这不是实时知乎同步。** 上游数据集可能滞后数周；它没变化不等于作者当天没有回答。需要跟踪作者每日新回答时，必须另接知乎登录态 API 或人工导出的来源，并单独留档。

## 1. 触发与增量抓取

以下命令都在本仓库根目录（`mocangli-brain/`）运行：

```sh
python3 scripts/sync_corpus.py --check   # 只检查：不写语料、不写 manifest
python3 scripts/sync_corpus.py           # 检查并并入新增/变更
```

脚本会：

1. 读取 Hugging Face 数据集元数据（dataset sha、lastModified）；如果与 `data/manifest.json` 一致且条数相同，直接报告 unchanged。
2. 否则按 `author_token = 'canglimo'` 重新拉取分页，与 `data/answers.jsonl` 按 id 比对。
3. 只并入新增 id，并更新发生变化 id 的正文/赞数/标题；旧语料中已有而最新结果没返回的 id 保留在本地，不删除。
4. 重写 `data/manifest.json`，并向 `data/sync-log.jsonl` 追加一条含 `new_ids` / `changed_ids` 的记录。
5. 输出 `new: N · changed: M`。`--check` 只看 diff；`--force` 忽略来源元数据缓存。

已知限制：同步对象是公开 Kaggle/Hugging Face 语料里的快照，不是实时知乎爬虫。只要上游没收录，新回答不会出现；没有新行时不要伪造“最新”。需要实时补充时，可以先找新的公开来源，再单独处理。

## 2. 新回答评审

如果 `new > 0`：

1. 读 `data/sync-log.jsonl` 的最后一条（或直接筛选新增 id），逐条看问题、日期、赞数、正文。不要只看标题。
2. 给每篇新增材料记三件事：
   - 新主题（旧语料没覆盖）？
   - 新证据（对旧论点的支持）？
   - 反例或修正（与旧模型冲突）？
3. 更新阈值：
   - 1–2 篇同题材、且只是重复旧观点：只补语料和证据链接；不改八条公理。
   - 出现新的稳定主题，或多个新增回答共同支持的新机制：在 `docs/COGNITIVE_MODEL.md` 讨论，并把真正通用的思考动作加入 `persona.md`。
   - 与旧观点冲突：优先记录为“时间变化/适用条件变化/张力”，不要无声覆盖；若新回答明确修正旧说法，写清旧结论的日期与范围。
4. 不要为了“看起来迭代了”而堆新增原则。公理越少越可用；进 persona 的每一条都必须能在至少两篇回答里找到重复的思考动作。

## 3. 必须同步修改的文件

如果新增了回答（即使模型没改）：

- `data/answers.jsonl`、`data/manifest.json`、`data/raw/zhihu-qa-canglimo.raw.json`、`data/sync-log.jsonl`：由 `scripts/sync_corpus.py` 自动写（前三个数据文件不提交）。
- `persona.md` 的「语料工具与引用」段：篇数、时间范围、作者总回答数（若有变化）。
- `README.md` 的语料段，以及 `docs/COGNITIVE_MODEL.md` 顶部的范围说明。
- `docs/EVALUATION.md`：补一条本次检查/迭代记录。
- 如模型或引用变更：`docs/COGNITIVE_MODEL.md` 和 `persona.md` 的相应内容；在 `docs/CHANGELOG.md` 追加日期、新增 id 数量、改了什么、为什么。

## 4. 构建、验证与生效

```sh
python3 scripts/build_bundle.py
node scripts/selftest.mjs
```

- `build_bundle.py` 从 `persona.md` 重新生成 `cordis.patch.yml`；改了 persona 必须重跑。
- `selftest.mjs` 从 manifest 取数量，校验 id 唯一、chars/votes 汇总、docs 引用 URL 在语料里、搜索/读取工具行为。
- 用 `plugin_manager` 对 `include:preset-mocangli-brain` 调用 `set_plugin enabled:true` 触发重载（或重新安装 bundle），新开 session 使用新版本。已有 session 不会自动换 prompt。
- 如果没有新回答，不修改模型、不升级版本；只保留检查记录 (sync-log) 即可。

## 5. 本轮结论（2026-12-17）

`sync_corpus.py --check` 和同步均得到：

```
new: 0 · changed: 0 · absent-from-latest: 0
```

数据源 `dataset_sha=0b617c7fb65b2e56a0eb082d50506596bf07d0ff` 未变，仍为 842 条。因此本轮**未改认知模型与系统提示**，只补上增量同步、manifest 与评审协议。
