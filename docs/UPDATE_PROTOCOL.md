# 增量迭代协议

目标：公开数据集快照出现新回答时，语料、证据链和认知模型一起更新，而不是只堆文件、让 prompt 停在旧版本。

**这不是实时知乎同步。** 上游数据集可能滞后数周；它没变化不等于作者当天没有回答。需要跟踪作者每日新回答时，必须另接知乎登录态 API 或人工导出的来源，并单独留档。

## 0. 实时知乎来源

安装可选依赖并登录一次：

```sh
python3 -m venv data/live-venv
data/live-venv/bin/pip install -r requirements-live.txt
export ZHIHU_CLI_HOME="$PWD/data/zhihu-cli"
data/live-venv/bin/zhihu auth paste
```

之后：

```sh
data/live-venv/bin/python scripts/sync_live.py --check   # 只检查，不写语料
data/live-venv/bin/python scripts/sync_live.py           # 并入新增回答
```

`sync_live.py` 以 `data/manifest.json` 的 `last_created` 为断点，从知乎作者接口拉取更新的回答，只合并新 id。知乎登录态缓存在 `data/zhihu-cli/`（不提交），脚本不会打印或写入仓库。公开快照同步和实时同步互相独立；任一新回答进入语料后，都要先评审再决定是否改模型。脚本会核对新回答的 `answer_type`：`paid_column_content` 的公开 `content` 通常只是付费墙前的公开试读，先按 `answer_type=paid_column_content`、`content_scope=paid_column_free_preview`、`is_partial=true` 保存；真正的免费全文以专栏 items 的 `is_free=1` 为准。`content_need_truncated` 对这类条目可能仍是 false，不能作为全文判断依据。

付费专栏里有两类必须分开：

- `is_free=1`：作者在专栏中明确标记免费的全文，可能是回答或文章。用 `scripts/sync_free_columns.py` 通过 `/members/{token}/column-contributions`（需要 `skip_app_headers=True`）找出全部付费专栏，再读每个专栏的 items；免费全文取 `paid_info.content`，写为 `content_scope=paid_column_free_full`、`is_free=true`、`is_partial=false`。
- 非免费：只有公开试读。不能把 `paid_info.content` 当作公开正文，也不能用长度或 `content_need_truncated` 猜免费；已有付费回答由该脚本明确标为 `content_scope=paid_column_free_preview`、`is_free=false`、`is_partial=true`，不在语料里的非免费条目不新增。

```sh
data/live-venv/bin/python scripts/sync_free_columns.py --check   # 只检查，不写语料
data/live-venv/bin/python scripts/sync_free_columns.py           # 同步免费全文并标记试读
```

脚本会打印 `paid columns`、`items`、`is_free items`、新增/更新的免费回答与文章数、被标记的试读行数。当前 5 个付费专栏、542 条去重 items、47 条 `is_free=1`（39 篇回答 + 8 篇文章）；免费内容与试读的计数由 manifest 的 `paid_column_free_full_answers`、`paid_column_free_full_articles`、`paid_column_free_previews` 分列。

注意：这里的“免费条目”包含回答和文章。专栏页的“免费”标识也会标在回答上；按 `type=article` 统计的免费文章是 8 篇，不要和 47 条免费条目混为一谈（例如《关系主权》27 条免费条目中只有 1 篇是文章，其余 26 条是回答）。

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

先在最终回复中按以下统一格式逐篇提炼本批新增回答（即使本轮不改模型，也要给出）：

- 每篇：标题（附知乎原文链接）、日期、赞数、字数；
- **核心观点**：1–2 句；
- **要点**：3–7 条，保留原文的条件、边界和反例，不要只复述标题；
- 本批末尾：横向总结、语料总数；付费专栏免费全文/试读说明数量，其他被跳过的内容说明原因。
- 付费专栏免费全文或试读也按同一格式逐篇列出，但标注“免费全文（回答/文章）”或“付费回答试读（节选）”；只提炼可见内容，不补写、不推测付费墙后的内容。

完成提炼后，再继续下面的评审：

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
- 付费专栏免费内容由 `scripts/sync_free_columns.py` 写入；manifest 区分 `documents`、`answers`、`articles`、`full_answers`、`full_articles`、`full_documents`、`paid_column_free_full_answers`、`paid_column_free_full_articles`、`paid_column_free_previews`。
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

## 5. 上一次结果（2026-12-21）

公开快照仍是 842 条（数据集未变）；登录态实时接口从 2026-10-17 起取到 274 条，去重后**新增 273 条**，语料变为 **1,115 条**（1,307,493 字符，2026-12-20 为止；实时主页显示作者共 8,428 篇回答）。

本轮按协议评审后，保留八条公理，增补三项动作进 `persona.md` / `docs/COGNITIVE_MODEL.md`：

1. 用“临近可能”和约三个月的反馈周期替代空泛长期主义；
2. 旧定义卡住时，先小成本行动，再由反馈倒推定义；
3. 对自己诚实，承认知道与做到之间的差距；劝告先看对方的真实资源与退路。

## 6. 上一次结果（2026-12-28）

登录态实时接口从 2026-12-20 起取到 29 条候选，发现 27 条新回答。其中 2 条是 `paid_column_content`，只有付费墙前节选，未纳入全文语料；实际新增 25 篇。语料变为 **1,140 条**（1,323,025 字符，2016-08-21 至 2026-12-27；作者主页当时显示 8,455 篇回答）。

按协议评审后没有新增公理或改变八步流程；在 `persona.md` 行动清单新增“认知卸载”，并在 `docs/COGNITIVE_MODEL.md` 记录“聪明/智慧”“先写验收标准”“贫困循环”等增量证据。`scripts/sync_live.py` 也加上了付费专栏节选的检测。

## 7. 上一次结果（2026-12-31）

登录态实时接口从 2026-12-27 起拉取 12 条，发现 5 篇完整回答（2026-12-28 至 2026-12-30）；另有 4 篇是 `paid_column_content`，当时按“只收全文”的规则跳过（它们在 v1.4.0 中已按免费试读节选纳入）。语料变为 **1,145 条**（1,326,037 字符，2016-08-21 至 2026-12-30；作者主页显示 8,464 篇回答）。

评审后八条公理与八步流程不变；在 `persona.md` 行动清单新增“拒绝时不必把理由讲全”，在 `docs/COGNITIVE_MODEL.md` 记录主要矛盾/精力配置、强弱与恐弱、阶层跨越的概率清单、私密影像的不可逆风险等增量证据。本次也把“每次新增回答先按标题、日期、赞数、字数、核心观点、要点逐篇提炼”的汇报模式写入本协议和定时任务。

## 8. 上一次结果（2027-01-01，v1.4.0）

用 `--since 2026-12-20` 重扫，取到 39 条，补录 1 篇全文（《回望 2026，展望 2027，你的新年愿望是什么？》，2026-12-31）和 6 篇此前跳过的付费专栏公开免费试读节选。语料变为 **1,152 条**（1,146 篇全文 + 6 篇付费试读；1,339,245 字符；2016-08-21 至 2026-12-31；作者主页显示 8,465 篇回答）。

付费试读只保存公开 `content`，不采用 `paid_info.content`，并标记 `content_scope=paid_column_free_preview`、`is_partial=true`。评审未改八条公理、八步流程与 persona 行动清单；只在 persona 阅读规则补充“付费试读不是全文，引用需注明”。`scripts/sync_live.py`、`index.js`、`scripts/selftest.mjs` 和 manifest 统计都加入了试读区分；版本升至 1.4.0。后来按专栏 `is_free` 复核发现这 6 条中 3 条其实是免费全文（已在 v1.5.0 补全），另外 3 条仍为试读。

## 9. 最近一次结果（2027-01-01，v1.6.0）

`sync_free_columns.py` 首次扫描 5 个付费专栏：原始分页 543 条、去重后 541 条 items，46 条 `is_free=1`（38 篇回答 + 8 篇文章）；补全 11 篇已有回答，新增 27 篇回答和 8 篇文章，80 条非免费付费回答标记为试读节选。

随后再次检查（2027-01-01 16:32）：items 542（+1），`is_free=1` 47 条（+1 回答，39 篇回答 + 8 篇文章）；新增 1 篇 2027-01-01 的免费回答（`2122304218551930957`）。最终语料 **1,188 条**（1,100 篇公开回答全文 + 8 篇付费专栏免费文章 + 80 条付费回答试读节选）；1,508,816 字符；1,263,634 赞同；2016-08-21 至 2027-01-01；作者主页显示 8,466 篇回答。八条公理、八步流程和 persona 行动清单未改；版本升至 1.6.0。
