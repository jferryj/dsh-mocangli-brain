# 变更记录

## 2027-01-01 — v1.6.0 补入新的免费回答（1,188 条）

- 再次检查付费专栏：5 个专栏的 items 为 542 条（+1），`is_free=1` 47 条（39 篇回答 + 8 篇文章）；新增 1 篇 2027-01-01 的免费回答 `2122304218551930957`（75 赞、1,316 字，主题为“主动入局拥抱 AI 还是先观望”）。`sync_live.py` 先将其识别为付费回答预览，随后 `sync_free_columns.py` 按 `is_free` 升级为免费全文。
- 语料：1,187 → 1,188 条 = 1,100 篇公开回答全文 + 8 篇付费专栏免费文章 + 80 条付费回答试读节选；1,508,816 字符；1,263,634 赞同；2016-08-21 至 2027-01-01；作者主页 8,466。
- 口径：`paid_column_free_full_articles` 只统计 `type=article` 的免费文章（8 篇）；免费条目合计 47（39 篇回答 + 8 篇文章）。专栏页的“免费”也包含回答；例如《关系主权》27 条免费条目中仅 1 篇是文章，其余 26 条是回答，均已在语料中为全文。
- 八条公理、八步流程、persona 行动清单未改；版本升至 1.6.0。

## 2027-01-01 — v1.5.0 付费专栏免费全文纳入（1,187 条）

- 修正 v1.4.0 口径：当时把 6 条 `paid_column_content` 都按试读收录；按专栏 items 的 `is_free` 复核，其中 3 条（`2118785407756325045`、`2119836032212510221`、`2121651237527541590`）是免费全文，另外 3 条（`2121357709907968933`、`2121670871911813436`、`2121998175678616368`）仍为试读。
- 新增 `scripts/sync_free_columns.py`：用 `/members/canglimo/column-contributions` 找出 5 个付费专栏，读取每个专栏 items 的 `is_free`；只收录 `is_free=1` 的免费全文（回答与文章）。扫描 541 条去重 items，46 条免费（38 篇回答 + 8 篇文章）；补全 11 篇已有回答，新增 27 篇回答和 8 篇文章。80 条非免费付费回答（77 条原有 + 3 条 v1.4.0 新增）标记为 `partial=true` 试读节选。v1.4.0 新增的 2026-12-31 全文保留。
- 语料：1,152 → 1,187 条 = 1,099 篇公开回答全文 + 8 篇付费专栏免费文章 + 80 条付费回答试读节选；字符 1,339,245 → 1,507,500；赞同 1,253,328 → 1,263,559；最新日期仍为 2026-12-31；作者主页 8,465。
- 数据模型：回答与文章统一在 `data/answers.jsonl`，新增 `content_type=answer|article`、`content_scope`、`is_free`、`is_partial`、`column_id`、`column_title` 等；manifest counts 改为 `documents`、`answers`、`articles`、`full_answers`、`full_articles`、`full_documents`、`paid_column_free_full_answers`、`paid_column_free_full_articles`、`paid_column_free_previews` 等，不再把文章叫 answer。
- 工具：`mocangli_search` / `mocangli_read` 返回 `kind`（answer/article）与 `partial`；`scripts/selftest.mjs` 校验免费全文/试读/文章与计数；`scripts/sync_corpus.py` 保护已补全的付费专栏行，避免公开快照覆盖；`scripts/build_bundle.py` 描述区分全文回答、免费文章与试读。
- persona 阅读规则加入 `kind: article`、`partial: true` 的引用边界；八条公理、八步流程与行动清单未改。新增同步脚本并纳入包；版本升至 1.5.0。

## 2027-01-01 — v1.4.0 付费专栏免费试读纳入（1,152 条）

- 付费专栏回答不再整篇跳过：保留接口公开返回的 `content` 免费试读节选，标记 `answer_type=paid_column_content`、`content_scope=paid_column_free_preview`、`is_partial=true`。不使用 `paid_info.content`（可能包含非公开/付费正文），也不把试读计为全文。
- 纳入此前跳过的 6 篇付费专栏免费试读：`2118785407756325045`、`2119836032212510221`、`2121357709907968933`、`2121651237527541590`、`2121670871911813436`、`2121998175678616368`；同时补入 1 篇全文《回望 2026，展望 2027，你的新年愿望是什么？》（`2122009729828393200`，2026-12-31）。
- 语料：1,145 条全文 → 1,152 条（1,146 篇全文 + 6 篇付费试读）；字符 1,326,037 → 1,339,245；赞同 1,252,701 → 1,253,328；最新日期 2026-12-30 → 2026-12-31；作者主页总回答数 8,464 → 8,465。
- 工具与统计：`mocangli_search` / `mocangli_read` 返回 `partial` 标记；manifest 增加 `full_answers` 与 `paid_column_free_previews`；`scripts/build_bundle.py` 的 preset 描述区分全文与试读；`scripts/selftest.mjs` 增加试读校验。`scripts/sync_live.py` 遇到未知 `answer_type` 时中止写入。
- 八条公理、八步流程与 persona 行动清单未改；只在 persona 阅读规则补充“付费试读不是全文，引用需注明”。版本升至 1.4.0。

## 2026-12-31 — v1.3.0 第三批实时语料（1,145 篇）

- 通过登录态接口检查 `since=2026-12-27`：拉取 12 条，新增 5 篇完整回答（2026-12-28 至 2026-12-30）；4 篇是 `paid_column_content` 付费专栏预览，已按规则跳过。
- 语料：1,140 → 1,145 篇；1,323,025 → 1,326,037 字符；1,252,228 → 1,252,701 赞同；最新回答日 2026-12-27 → 2026-12-30；作者主页显示总回答 8,455 → 8,464。
- 新增 5 篇：《文学系学生，感觉自己啥也没学到，能不能给我一些建议？》《拒绝请求时把理由说得很详细，为什么反而容易引起误会？》《普通女孩怎么做能改变命运，实现阶级跨越？》《强者心态是明确知道自己与弱者根本无法共处，所以哪怕生长于烂泥之中，依然奋力创造自己的世界。您认同吗？》《男朋友想拍私密视频，我不舒服但怕他失望，怎么办？》。
- 模型：`persona.md` 行动清单新增“拒绝时不必把理由讲全”；`docs/COGNITIVE_MODEL.md` 增补主要矛盾/精力配置、强弱与恐弱、阶层跨越、私密影像风险等证据。八条公理、八步流程未改。
- 固定汇报模式：每次有新增回答，最终回复先按“标题与链接、日期、赞数、字数、核心观点、要点”逐篇提炼，再做后续协议更新；此规则写入 `docs/UPDATE_PROTOCOL.md` 与定时任务。
- 同步更新全部当前统计；版本升至 1.3.0。

## 2026-12-28 — v1.2.0 第二批实时语料（1,140 篇）

- 通过登录态接口检查 `since=2026-12-20`：拉取 29 条候选、发现 27 条新回答；其中 2 篇是付费专栏回答（`answer_type=paid_column_content`），只返回付费墙前节选，`content_need_truncated` 却仍为 false，没有混入全文语料；实际新增 25 篇完整回答。
- 语料：1,115 → 1,140 篇；1,307,493 → 1,323,025 字符；1,250,627 → 1,252,228 赞同；最新回答日 2026-12-20 → 2026-12-27；作者主页显示总回答数 8,428 → 8,455。
- 修复 `scripts/sync_live.py`：对新回答核对 `answer_type`，跳过 `paid_column_content`，核对失败时中止写入。
- 模型：`persona.md` 行动清单新增“认知卸载”；`docs/COGNITIVE_MODEL.md` 增补 12 月下旬的增量证据（聪明与智慧、先写验收标准、贫困循环）。八条公理、八步思考流程未改。
- 同步更新 README、DETAIL、locale、EVALUATION、UPDATE_PROTOCOL 的当前统计；版本升至 1.2.0。

## 2026-12-27 — v1.1.2 适配 DSH 0.4

- 将 `engines.dsh` 从 `^0.3.0-rc.3` 更新为 `^0.4.0-rc.1`，修复 DSH 0.4.0-rc.1 因版本不兼容而拒绝加载的问题。
- 按 DSH 0.4.0-rc.1 的升级说明核对本插件所用接口：`ctx.tools.register` / `ToolDefinition` 仍兼容，preset 未引用已移除的 `@deepseek-ai/dsh-agent-tool-presentation`，其余升级项不涉及本插件。
- README 与发布说明同步为 DSH `0.4.x` 要求。本次只做兼容性修复，不改语料、模型、persona 或工具实现。

## 2026-12-21 — v1.1.1 修正展示计数

- 修正 preset 描述、locale 中英文描述、工具描述、包描述中残留的“842 篇”旧计数。
- `build_bundle.py` 改为从 `data/manifest.json` 读取最新篇数生成 preset 描述，避免下次同步后又忘记更新。
- 实际语料自 v1.1.0 起已是 1,115 篇；本版本只修展示与描述，不改模型内容。

## 2026-12-21 — 增加知乎登录态实时同步

- 新增 `scripts/sync_live.py`：用可选的 `zhihu-toolkit` + 本机知乎登录态读取作者最新回答，与本地语料按 id 去重后合并。
- 新增 `requirements-live.txt`（固定 `zhihu-toolkit==0.5.0`）与实时同步说明；登录态放在 `data/zhihu-cli/`，已 `.gitignore`。
- 实时同步默认从 `data/manifest.json` 的 `last_created` 续抓，仅补新 id；它不会自动改 persona，仍需按 `UPDATE_PROTOCOL.md` 评审。
- 版本升到 `1.1.0`；未登录态时原快照同步逻辑不受影响。
- **首次实时补抓结果**：从 2026-10-17 起共取 274 条，新增 273 条，语料从 842 条变为 1,115 条（1,307,493 字符，至 2026-12-20）。新增“临近可能 / 三个月反馈”“行动先于定义”“对自己诚实”三个动作进 persona；八条核心公理保持不变。

## 2026-12-21 — 澄清数据源时效

- 明确：`sync_corpus.py` 只同步 Hugging Face 公开数据集快照，不是实时知乎；快照没变不等于作者当天没有回答。
- 更新 README、`UPDATE_PROTOCOL.md` 和定时检查的提示文案，避免把“数据集未更新”说成“作者没有新回答”。

## 2026-12-17 — 首次公开发布

- 已创建公开仓库：<https://github.com/jferryj/dsh-mocangli-brain>，`main` 分支已推送。
- README 与 `package.json` 写入实际仓库地址；公开安装目标为 `https://github.com/jferryj/dsh-mocangli-brain`。
- 公开包仍不含回答正文；MIT 许可与 `DATA_NOTICE.md` 边界不变。

## 2026-12-17 — 开源发行准备

- 包名改为公共名 `dsh-mocangli-brain`，`private:false`，新增 MIT `LICENSE` 与 DSH `engines` 声明。
- 公开仓库和 npm 包不包含回答正文：`data/answers.jsonl`、`data/raw/`、`data/sync-log.jsonl` 列入 `.gitignore`，`package.json` 的 `files` 也不含它们；语料改由使用者运行 `scripts/sync_corpus.py` 按需拉取。
- `index.js` 改为懒加载语料；未初始化时 preset 仍可安装，调用检索会提示同步命令；同步后无需重启。
- `scripts/sync_corpus.py`、`build_bundle.py`、`selftest.mjs` 迁移到仓库相对路径；自测支持“未初始化语料”的公共仓库模式。
- 新增 `DATA_NOTICE.md`、`docs/RELEASE.md` 和完整安装/开源发布说明。

## 2026-12-17 — 增量同步，本轮无新回答

- 新增 `scripts/sync_corpus.py`：按作者 token 从公开 Hugging Face 数据集增量同步，支持 `--check` / `--force`。
- 新增 `data/manifest.json`：记录数据源 sha、最后修改时间、条数、字符数、日期范围、作者总回答数和语料哈希。
- 新增 `data/sync-log.jsonl`：每次检查/同步的来源状态与 new/changed id（公开仓库不提交）。
- 新增 `docs/UPDATE_PROTOCOL.md`：新回答出现后的评审、修订和 reload 流程。
- `scripts/selftest.mjs` 改为读取 manifest 校验，避免后续增量导致测试硬编码失效。
- 设置每周一 10:00（Asia/Shanghai）定时检查；仅在发现新增或变更回答时进入评审迭代。
- **检查结果：无新增**。数据源 sha 仍为 `0b617c7fb65b2e56a0eb082d50506596bf07d0ff`，过滤结果 842 条，`new=0 changed=0`。`persona.md` 核心模型与 `COGNITIVE_MODEL.md` 观点内容未改。

## 2026-12-17 — 初始版本

- 抓取 842 篇墨苍离公开高赞回答（2016-08-21 至 2026-10-17，877,776 字符）。
- 提炼 8 条底层假设、8 步思考流程、表达指纹与边界，写入 `persona.md`。
- 实现 `mocangli_search` / `mocangli_read`，在 `mocangli-brain` preset 中装配。
- 安装 bundle `dsh-mocangli-brain`，完成无模型自测、引用校验与 preset 装配验证。
