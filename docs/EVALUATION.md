# 验收记录

初始验收：2026-12-17；实时增量验收：2026-12-21；DSH 0.4 兼容验收：2026-12-27；第二批实时增量验收：2026-12-28；第三批实时增量验收：2026-12-31；付费专栏免费试读纳入验收：2027-01-01；付费专栏免费全文验收：2027-01-01（Asia/Shanghai）

## 付费专栏免费全文验收（2027-01-01）

- 通过 `column-contributions`（该接口需要 `skip_app_headers=True`，否则 500）确认作者只有 **5 个付费专栏**；扫描 5 个专栏原始分页共 543 条、去重后 **541 条 items**，按 items 的 `is_free` 得到 **46 条免费内容**：38 篇回答 + 8 篇文章。
- 再次检查（2027-01-01 16:32）：items 变为 **542**（+1），`is_free` 47 条（39 篇回答 + 8 篇文章）；新增 1 篇 2027-01-01 的免费回答 `2122304218551930957`（75 赞、1,316 字）。`sync_live.py` 先将其作为付费回答预览并入，`sync_free_columns.py` 随后按 `is_free` 升级为免费全文。
- `python3 scripts/sync_free_columns.py --check` 输出：`paid columns: 5; items: 541; is_free items: 46 (38 answers + 8 articles)`；`free added: 27 answers + 8 articles; free updated: 11 answers + 0 articles; preview rows marked: 80`。
- 免费全文取 `is_free=1` 条目的 `paid_info.content`（转换为 Markdown）；非免费条目的 `paid_info.content` 不写入。80 条非免费付费回答（77 条原有 + v1.4.0 新增的 3 条）保留公开 `content` 并标记 `content_scope=paid_column_free_preview`、`is_partial=true`、`is_free=false`；另有 3 条 v1.4.0 的“试读”复核为免费全文并补全。
- 语料：1,152 → **1,188 条** = 1,100 篇公开回答全文 + 8 篇付费专栏免费文章 + 80 条付费回答试读节选；字符 1,339,245 → 1,508,816；赞同 1,253,328 → 1,263,634；时间范围 2016-08-21 至 2027-01-01；作者主页 8,466。同步后还统一修正了 42 条旧试读条目的 `chars` 字段与正文长度不一致（manifest 总字符数不变）。
- 评审：八条公理、八步流程与 persona 行动清单未改；`persona.md` 阅读规则补充 `kind: article` 与 `partial: true` 的引用边界。`index.js` 的 search/read 增加 `kind`；manifest counts 改为 `documents` / `answers` / `articles` / `full_*` 等；`scripts/sync_corpus.py` 保护补全行不被公开快照覆盖。
- 口径：`paid_column_free_full_articles=8` 只统计 `type=article` 的免费文章；免费条目合计 47（39 篇回答 + 8 篇文章）。专栏页的“免费”标识也会出现在回答上：例如《关系主权》的 27 条免费条目里仅 1 篇是文章，其余 26 条是回答，均已在语料中为全文。
- `python3 scripts/build_bundle.py` 成功（`cordis.patch.yml` 8,073 字符）；`node scripts/selftest.mjs --require-data` 通过：`selftest ok: 1188 documents (1180 answers + 8 articles; 1108 full + 80 partial previews), 1508816 chars, 27 cited URLs verified, 2 tools`。
- 安装：`plugin_manager install_bundle` 指向 `github:jferryj/dsh-mocangli-brain#74b704e1eda7c45b87eddc6832576efc2689a657`，安装目录已是 v1.5.0；返回 `application: restart-required`（unmanaged-plugin），重启 DSH 后新 preset 才生效。安装器再次清空 `data/answers.jsonl`，已从工作区副本恢复（SHA-256 `1e68f618bc659045a04f277fe34930668ee6a83f26fa91a8f9030fd7ea3657e6`），安装版 selftest 通过。实测：截图那篇 `2102053242276406734` 现为免费全文（`partial=false`，7,759 字），文章 `2115828709919810673` 为 `kind=article`（18,945 字），`2121670871911813436` 仍为试读（`partial=true`）。
- 升级安装 v1.6.0：`plugin_manager install_bundle` 指向 `github:jferryj/dsh-mocangli-brain#282307932bdc95e533858609651ee4a554cc00c8`；首次 GitHub 拉取超时，重试成功；安装目录已是 v1.6.0，返回 `application: restart-required`。安装器再次清空 `data/answers.jsonl`，已从工作区恢复（SHA-256 `dc6424f50fc9106160b49cd2d18d34af1d4d9c0e9588ce781a851b534fb18919`），安装版 selftest 通过；实测新增免费回答 `2122304218551930957` 为 `partial=false`，《关系主权》中的免费回答样本 `2074956389114439161`、`2036798673229763607` 也都是 `partial=false`。

## 付费专栏免费试读纳入验收（2027-01-01）

- 旧逻辑把 `paid_column_content` 整篇跳过；本次改为只纳入公开的 `content` 免费试读节选，并标记 `answer_type=paid_column_content`、`content_scope=paid_column_free_preview`、`is_partial=true`。不采用 `paid_info.content`：其中 3 条的 `paid_info.content` 更长且结尾完整，但 `has_purchased=false`，可能是付费正文。
- `scripts/sync_live.py --check --since 2026-12-20` 返回 `fetched=39 valid=39 skipped=0`；`new full answers: 1`（`2122009729828393200`）；`new paid-column free previews: 6`（`2118785407756325045`、`2119836032212510221`、`2121357709907968933`、`2121651237527541590`、`2121670871911813436`、`2121998175678616368`）。
- 最终语料 1,152 条（1,146 篇全文 + 6 篇付费试读）：1,145 → 1,152；1,326,037 → 1,339,245 字符；1,252,701 → 1,253,328 赞同；最新日期 2026-12-30 → 2026-12-31；2027-01-01 主页总回答数 8,465。manifest 单列 `full_answers` 与 `paid_column_free_previews`。
- 评审：八条公理、八步流程和 persona 行动清单未改；`persona.md` 阅读规则补充“`partial: true` 是付费专栏公开免费试读节选，不是全文，引用需注明”。`index.js` 的 search/read 输出 `partial` 标记；`scripts/selftest.mjs` 增加试读校验。
- `python3 scripts/build_bundle.py` 成功（`cordis.patch.yml` 7,956 字符）；`node scripts/selftest.mjs --require-data` 通过：`selftest ok: 1152 answers (1146 full + 6 paid-column free previews), 1339245 chars, 27 cited URLs verified, 2 tools`。
- 安装：`plugin_manager install_bundle` 指向 `github:jferryj/dsh-mocangli-brain#d4ce40ba2e876e5066f3792576b2cea62dcb2ba6`，安装目录已是 v1.4.0；返回 `application: restart-required`（unmanaged-plugin），当前进程仍持有旧插件实例，重启 DSH 后新 preset 才生效。安装器再次清空 `data/answers.jsonl`，已从工作区副本恢复（SHA-256 `2235d1557081b7bcd3fe01db26ec190ae0b6bf743fc9a7523eff2c7113c54b6b`），安装版 selftest 通过；检索「勇敢 鲁莽」命中 `2118785407756325045` 且 `partial=true`，读取该条同样返回 `partial=true`。

## 第三批实时增量验收（2026-12-31）

- `scripts/sync_live.py --check`（since=2026-12-27）返回 `fetched=12 valid=12 skipped=0 new=5`；其中 4 篇 `paid_column_content`（`2121357709907968933`、`2121651237527541590`、`2121670871911813436`、`2121998175678616368`）被识别为付费预览并跳过，未写入语料。
- 最终新增 5 篇完整回答：语料 1,140 → 1,145 条，1,323,025 → 1,326,037 字符，1,252,228 → 1,252,701 赞同，最新日期 2026-12-27 → 2026-12-30；2026-12-31 主页总回答数 8,464。
- 评审：八条公理、八步流程未改。新增「拒绝时不必把理由讲全」进 `persona.md` 行动清单（本次新回答 1 篇，另有 2026-07-21、2026-11-13、2026-06-07 等旧回答支持）；主要矛盾/精力配置、强弱与恐弱、阶层跨越清单、私密影像不可逆风险记入 `docs/COGNITIVE_MODEL.md`。
- `python3 scripts/build_bundle.py` 成功（`cordis.patch.yml` 7,848 字符）；`node scripts/selftest.mjs --require-data` 通过：`selftest ok: 1145 answers, 1326037 chars, 26 cited URLs verified, 2 tools`。
- 安装：`plugin_manager install_bundle` 指向 `github:jferryj/dsh-mocangli-brain#8a5e21c3d5e6d0a39bfd277736e6cd926afa4744`，安装目录已是 v1.3.0；返回 `application: restart-required`（unmanaged-plugin），当前进程仍持有旧插件实例，重启 DSH 后新 preset 才生效。安装器再次清空 `data/answers.jsonl`，已从工作区副本恢复（SHA-256 `74854c7e8e3b4b54916d697f32d334050dcc3390af8268e013d3f7281b0bf811`），安装版 selftest 通过；检索「私密视频」命中 2121563064185233618，「拒绝 解释」命中 2120877201222641580。

## 第二批实时增量验收（2026-12-28）

- `scripts/sync_live.py --check`（since=2026-12-20）返回 `fetched=29 valid=29 skipped=0 new=27`。
- 逐条查 `answer_type`：其中 2 篇是 `paid_column_content`（`2118785407756325045`、`2119836032212510221`），正文只会返回付费墙前的节选，`content_need_truncated` 却仍为 false。首次同步曾把 2 篇预览当全文并入；已从 `answers.jsonl` 剔除并修正 manifest / sync-log。`sync_live.py` 现会对新回答查 `answer_type`：跳过付费专栏节选；无法核对时中止，不写语料。
- 最终新增 25 篇完整回答：语料 1,115 → 1,140 条，1,307,493 → 1,323,025 字符，1,250,627 → 1,252,228 赞同，最新日期 2026-12-20 → 2026-12-27；2026-12-28 主页总回答数 8,455。
- 修正后复跑 `--check`（since=2026-12-27）：`fetched=3 new=0`，确认无遗漏。
- 评审：不推翻八条公理。新增「认知卸载」写进 `persona.md` 行动清单（语料 4 篇提及）；「聪明/智慧」「先写验收标准」「贫困循环」写入 `docs/COGNITIVE_MODEL.md` 的 12 月下旬证据段。
- `python3 scripts/build_bundle.py` 成功；`node scripts/selftest.mjs --require-data` 通过：`selftest ok: 1140 answers, 1323025 chars, 18 cited URLs verified, 2 tools`。`python3 -m py_compile scripts/sync_live.py` 通过。
- 安装：`plugin_manager install_bundle` 指向 `github:jferryj/dsh-mocangli-brain#c90483068e65893eccdd620c13d0ecf9cc27bcb3`，安装目录已是 v1.2.0；返回 `application: restart-required`（unmanaged-plugin），当前进程仍持有旧插件实例，重启 DSH 后新 preset 才生效。安装器再次清空 `data/answers.jsonl`，已从工作区副本恢复（SHA-256 `5ce97cfef1e20d8984e689954ee62074957c7fe8bf9cf8164ede741b435847d8`），安装版 selftest 通过。

## DSH 0.4.0-rc.1 兼容验收（2026-12-27）

- 故障：DSH `0.4.0-rc.1` 提示 `dsh-mocangli-brain@1.1.1` 不兼容（插件 `engines.dsh` 是 `^0.3.0-rc.3`）。
- 修复：v1.1.2 将 `engines.dsh` 改为 `^0.4.0-rc.1`。按 DSH 0.4.0-rc.1 升级说明核对：本插件只调用 `ctx.tools.register`（0.4 签名仍兼容），preset 未引用已移除的 `@deepseek-ai/dsh-agent-tool-presentation`（继承宿主原生工具注册树），其余升级项不涉及本插件。
- 安装：`plugin_manager install_bundle` 指向 `github:jferryj/dsh-mocangli-brain#b08ae4764610ccf8ca82ece2ec0c8cf47e9596c7`，返回 `application: applied`；UI 插件页显示 v1.1.2「运行中」，preset 选择器显示「墨苍离 · 认知模型」及 1,115 篇描述。
- 端到端：新建会话、选择该 preset，调用 `mocangli_search(query="模糊耐受度", limit=1)` 返回 `total=94`，首条为 `1992622882954687289`（2026-01-08，3755 赞）；`node scripts/selftest.mjs --require-data` 通过。
- 重装后公开包不含回答正文；已从工作区本地副本恢复 `data/answers.jsonl`（SHA-256 `4947ecec6036c0f5911d5a70b9e2d8d8e90ea3483266557d6dbf8624fbf0a531`，权限 600）再做上述实测。以后重装或升级需重新同步/恢复本地语料。

## 初始验收（2026-12-17）

| 项目 | 结果 |
|---|---|
| 语料完整性 | 842 条，id 全部唯一，author_token 全部为 `canglimo`；正文合计 877,776 字符 |
| 引用可追溯 | `docs/COGNITIVE_MODEL.md` 中的 8 个回答链接全部能在本地语料找到对应 URL |
| 自测脚本 | `node scripts/selftest.mjs` 通过：842 answers / 877,776 chars / 8 cited URLs / 2 tools |
| 检索 | 查询「深度思考 自我校准」能召回 2090202882184421544（《如何培养更强的深度思考能力？》）并给出片段 |
| 读取 | 2090202882184421544 按 maxChars=600 读取时准确截断为 600 字，原文 3532 字，truncated=true；未知 id 被拒绝 |
| Bundle 安装 | `plugin_manager install_bundle` 返回 `application: applied`，bundle 进入 desktop profile 的 bundles 列表 |
| Preset 配置 | `cordis_inspect Config.listConfigs` 出现 `include:preset-mocangli-brain` |
| 新 Agent 装配 | 创建真实新会话验证时，首个 request header 中已出现 `mocangli_read` 与 `mocangli_search`；会话内容中能看到「墨苍离 · 认知模型」与自检提示词，说明 persona 和两个检索工具被正确装配 |
| 清理 | 临时验收插件、它的悬空链接、它的测试会话与本目录外测试文件均已删除；当前 profile 只保留主 bundle |

## 实时增量验收（2026-12-21）

- 接入 MIT 许可的 `zhihu-toolkit==0.5.0`，从本机已登录知乎的浏览器会话导入登录态到 `data/zhihu-cli/`（已 `.gitignore`，不在仓库内）。
- `scripts/sync_live.py --check --since 2026-10-17` 返回：`fetched=274 valid=274 skipped=0 new=273`。
- 正式同步后本地语料 1,115 条，1,307,493 字符，1,250,627 赞同，时间延伸到 2026-12-20；没有重复 id，1,115 个问题。
- 新增 273 篇中，作者主页当前显示总回答 8,428；数据集基础快照仍为 842。
- 按 `UPDATE_PROTOCOL.md` 评审新增材料后：八条公理保留，新增“临近可能 / 三个月反馈”“行动先于定义”“对自己诚实”三个认知动作写入 `persona.md`，并更新 `docs/COGNITIVE_MODEL.md` 的证据与统计。
- 版本升到 `1.1.0`；`cordis.patch.yml` 由更新后的 persona 重建。
- 同步后 `node scripts/selftest.mjs --require-data` 通过：`1115 answers, 1307493 chars, 12 cited URLs verified, 2 tools`。同时修复了自测用 JS UTF-16 长度与 Python 码点计数不一致的问题（3 个 emoji 造成的 3 字符差）。
- v1.1.1 补查发现预设展示描述、locale、工具描述仍写“842 篇”；已全部改为 1,115，并让 `build_bundle.py` 从 manifest 动态读取当前篇数。实际语料在 v1.1.0 就是 1,115 条。

## 增量检查（2026-12-17 11:12 +08:00）

- 数据源元数据仍是 `lastModified=2026-11-11T17:04:19.000Z`、`sha=0b617c7fb65b2e56a0eb082d50506596bf07d0ff`。
- 重新按作者过滤：842 条；对比本地语料：`new=0 changed=0 absent=0`。
- 因此**本轮没有模型内容变更**；新增的是增量同步脚本、manifest 与评审协议。后续按 `docs/UPDATE_PROTOCOL.md` 执行。
- 直连知乎作者页仍被 403 安全验证拦截；公开搜索里 11–12 月出现的「墨苍离直播整理」类页面不是作者本人回答，不能直接并入语料。

## 未完成：模型端到端回答

用于验收的临时新会话确实创建并进入模型请求阶段，但模型 provider 在返回首个内容前失败，没有生成工具调用或最终回答：

- `deepseek-account` / `deepseek-flash`：多次尝试均为 `TRANSPORT`（DeepSeek Messages transport failed），5 次自动重试后结束。
- `deepseek-official` / `deepseek-flash`：同样为 `TRANSPORT`。
- `openai-codex` / `gpt-5.6-luna`：OAuth refresh 失败（401 invalid_refresh_token），未进入模型回答。

这些失败发生在模型回复之前，不能算 preset 的失败，也不能据此声称“新会话端到端已跑通”。已验证的边界是：**配置/bundle 激活、新 Agent 装配、工具 Schema、检索与读取实现、数据与引用**。若要在自己的会话里做最后确认，选「墨苍离 · 认知模型」后发一句：

> 用 mocangli_search 查「模糊耐受度」，再总结它是什么，并给出来源。

预期：先出现 `mocangli_search` 工具调用，再出现 `mocangli_read`（或直接用检索片段作答），并在回答中区分语料观点与推演。

## 复跑无模型测试

```sh
node scripts/selftest.mjs
```

## 开源发行准备（2026-12-17）

- 公共包名改为 `dsh-mocangli-brain`，`private:false`，添加 MIT 许可、`engines.dsh=^0.3.0-rc.3`、`DATA_NOTICE.md`、`.gitignore` 与发布文档。
- `npm pack --dry-run`（使用临时可写 npm 缓存）得到 20 个文件，确认**不含** `data/answers.jsonl`、`data/raw/`、`data/sync-log.jsonl`、`__pycache__`。
- 把包复制到临时目录并删除语料后运行 `node scripts/selftest.mjs`：通过，输出 `selftest (public, corpus not initialized) ok: 2 tools...`；`--require-data` 此时会按预期失败。说明别人 clone 后没有语料也能安装、启动 preset，按提示同步后再检索。
- 有语料时运行 `node scripts/selftest.mjs --require-data`：通过，输出 `842 answers, 877776 chars, 8 cited URLs verified, 2 tools`。
- 从 `@local/dsh-mocangli-brain` 迁移到 `dsh-mocangli-brain` 后，profile 的依赖和 bundle 列表已切到新包名。因为运行中的 Host 仍持有旧名字的已加载插件，plugin manager 对此切换返回 `application: restart-required`；需要重启一次 DSH 才会在界面使用新包。此后新安装的用户无需迁移。
