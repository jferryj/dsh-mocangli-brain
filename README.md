# 墨苍离 · 认知模型

一个跑在 DeepSeek Harness（DSH）里的 agent preset：把知乎作者墨苍离公开回答中的**认知动作**抽出来，变成一份可执行的思考协议，并配一个能回查原文的本地语料库。

它不是“墨苍离语录复读机”，也不是他本人。它继承的是：先拆题、再找机制、看条件和代价、反自审、最后落行动。

> **非官方项目**：不代表墨苍离，也没有得到他的认可或背书。本项目不随仓库/npm 包分发回答或文章正文；安装后由使用者按需从公开数据集获取。详见 [DATA_NOTICE.md](DATA_NOTICE.md)。
>
> **快照 ≠ 实时知乎**：`scripts/sync_corpus.py` 同步的是 Hugging Face 上的公开数据集快照，有数周采集滞后。要跟踪作者每天的新回答，请使用登录态的 `scripts/sync_live.py`（见下文）。当前本地语料已补到 2027-01-01。

## 装上之后能得到什么

- 新建会话时出现 preset：**墨苍离 · 认知模型**（id: `mocangli-brain`）。
- 一个约 3,600 字的系统提示：八个核心公理、八步思考检查表、面对事实/情绪/风险/评价等不同问题时的策略、表达风格与边界。
- 两个只读工具：
  - `mocangli_search`：在本地语料（公开回答与付费专栏免费文章）中检索，返回 id、类型、标题、日期、赞数、链接和片段；`partial: true` 表示付费文章的试读节选。
  - `mocangli_read`：按 id 读取正文片段，区分 `kind=answer/article` 与 `partial`。
- 能在需要时通过 DSH 自带的 bash、文件、网页、todo 等工具继续工作和查证。
- 人类可读的设计文档：[docs/COGNITIVE_MODEL.md](docs/COGNITIVE_MODEL.md)。

## 给别人的安装方式

要求：DSH `0.4.0-rc.1` 或兼容的 `0.4.x`、Python 3.10+ 和 `requests`（仅首次同步语料需要）。

### 方式 A：从 GitHub 安装（不需要先发 npm）

把本目录推到公开 GitHub 仓库后，让别人在 DSH 的 **Plugins / 插件 → Add plugin** 里把安装目标填成：

```text
https://github.com/jferryj/dsh-mocangli-brain
```

要固定版本，可以安装某一个 40 位 commit 的地址：

```text
https://github.com/jferryj/dsh-mocangli-brain#<40-char-commit>
```

DSH 也提供 `plugin_manager install_bundle`，其 `target` 可以传同一个安装地址。

> **更新 / 重装提示**：安装器会替换 profile 下的插件目录，`data/answers.jsonl`、`data/zhihu-cli/` 等本地生成文件不会保留。先备份，或重装后重新运行 `scripts/sync_corpus.py` / `scripts/sync_live.py` / `scripts/sync_free_columns.py`，再运行 `node scripts/selftest.mjs --require-data` 复核。

### 方式 B：发布到 npm 后安装

维护者执行 `npm publish --access public` 后，别人在 **Plugins / 插件 → Add plugin** 里填包名：

```text
dsh-mocangli-brain
```

当前 npm 上该名字未被占用；如被别人占用，改 `package.json` 的 `name` 并用新名字发布。

### 安装后：一次性初始化语料

**GitHub 和 npm 包都不包含回答或文章正文。** 安装 preset 后，在已安装包的目录运行：

```sh
cd "$DSH_PROFILE_DIR/node_modules/dsh-mocangli-brain"
python3 -m pip install requests   # 若尚未安装
python3 scripts/sync_corpus.py
```

脚本从 [KrisTHL181/zhihu-qa](https://huggingface.co/datasets/KrisTHL181/zhihu-qa) 按 `author_token = 'canglimo'` 拉取公开回答，写进 `data/answers.jsonl`（已被 `.gitignore` 排除）。**无需重启**：检索工具是懒加载的，同步完成后下一次调用会自动读到。

没有初始化语料时 preset 仍能装载，但调用 `mocangli_search` 会得到明确提示，告诉你去运行什么命令。

### 实时同步知乎新回答（可选）

`sync_live.py` 用知乎登录态调用「作者回答」接口，从本地最新回答日期继续往前抓，只并入新 id。它使用 MIT 许可的 [zhihu-toolkit](https://github.com/KrisTHL181/zhihu-toolkit) 处理登录与签名。

在本机终端里（建议用独立 venv，避免动系统 Python）：

```sh
cd "$DSH_PROFILE_DIR/node_modules/dsh-mocangli-brain"
python3 -m venv data/live-venv
data/live-venv/bin/pip install -r requirements-live.txt
export ZHIHU_CLI_HOME="$PWD/data/zhihu-cli"
data/live-venv/bin/zhihu auth paste
data/live-venv/bin/python scripts/sync_live.py --check
data/live-venv/bin/python scripts/sync_live.py
```

`zhihu auth paste` 会等你粘贴：在浏览器登录 `zhihu.com` → F12 → Network → 选一个 `www.zhihu.com` 的请求 → 复制完整 **Cookie**（含 `d_c0`、`z_c0`）或 Copy as cURL，粘贴后按 Ctrl+D。登录态存在 `data/zhihu-cli/`（已 `.gitignore`），不会进仓库。也可以不建 venv；如果你已经把 `zhihu` 命令装在 PATH，直接 `zhihu auth paste` 即可。

`--check` 只报告候选新回答，不写文件。去掉 `--check` 后会把**新增回答**并入本地语料并更新 `data/manifest.json`；不会自动改 `persona.md` 或 `docs/COGNITIVE_MODEL.md`，是否升格为模型修订仍按 [docs/UPDATE_PROTOCOL.md](docs/UPDATE_PROTOCOL.md) 评审。

### 同步付费专栏里的免费全文（可选）

`sync_free_columns.py` 读取作者的 5 个付费专栏（`column-contributions` 接口列出专栏，再读每个专栏的 items），按接口的 `is_free` 字段只收录**明确标记免费**的全文：回答和文章都收；`paid_info.content` 仅在 `is_free=1` 时作为免费全文使用。非免费的付费回答如果已在语料里，会标记为 `partial=true` 的试读节选；不在语料里的不新增。

```sh
data/live-venv/bin/python scripts/sync_free_columns.py --check
data/live-venv/bin/python scripts/sync_free_columns.py
```

它使用与 `sync_live.py` 相同的知乎登录态；`--check` 不写文件。`sync_live.py` 负责新回答，`sync_free_columns.py` 负责付费专栏里的免费全文和试读标记。

### 开始用

新建 Session，在 agent preset 选择器里选 **墨苍离 · 认知模型**（已有会话不会自动切换）。然后可以问：

- “用这套模型分析：为什么我明明知道该运动，却总是开始不了？”
- “墨苍离怎么看原生家庭和主体性？给我原文出处。”
- “我该不该辞职创业？按这套框架帮我拆。”
- “帮我把‘努力就会有回报’这个说法拆成可验证的机制。”

若问“他怎么看/说过什么”，agent 会先查本地语料，再区分原文、归纳和它自己的推演。涉及最新事实，会用网页工具核对。

## 语料（快照 + 实时补充）

- 作者：[墨苍离](https://www.zhihu.com/people/canglimo)，知乎 uid / url_token：`canglimo`。
- 来源：公开数据集 [KrisTHL181/zhihu-qa](https://huggingface.co/datasets/KrisTHL181/zhihu-qa)（9,229,394 条知乎回答，采集窗口约 2026-10-15 至 2026-10-22）。
- 公共数据集按 `author_token = 'canglimo'` 过滤得到 **842 篇**（截至 2026-10-17）；2026-12-21、2026-12-28、2026-12-31 与 2027-01-01 用登录态从知乎作者接口分四批补入 **304 篇全文**；2027-01-01 又从作者的 **5 个付费专栏**按 `is_free=1` 纳入 **47 条免费内容**（39 篇回答 + 8 篇文章；其中 28 篇回答和 8 篇文章为后来新增，11 篇已有回答补全为全文）。当前语料共 **1,188 条**：**1,100 篇公开回答全文 + 8 篇付费专栏免费文章 + 80 条付费回答公开试读节选**（`partial=true`，不是全文）。
- 时间：2016-08-21 至 2027-01-01；总字符数 1,508,816（含 80 条试读节选，不含付费正文）；合计 1,263,634 赞同；1,180 条回答对应 1,180 个不同问题，另有 8 篇文章。
- 这不是他的全部回答：数据集记录的快照中作者公开回答总数为 8,168，2027-01-01 实时主页显示 **8,466**。现有的 1,188 条仍不是全部；数据集有“作者路径最多 200 条、问题路径 ≥50 赞、正文 ≥200 字”等筛选，因此基础样本是**高赞偏置**的，仍不是全量档案。不能由此推断“没检索到 = 没说过”。
- 口径说明：`paid_column_free_full_articles` 只统计 `type=article` 的免费文章（当前 8 篇）；“免费条目”还包括回答（当前 39 篇）。专栏页面上的“免费”标识也会标在回答上：例如《关系主权》的 27 条免费条目里，26 条是回答，只有 1 篇是文章。
- 机器可读信息在 `data/manifest.json`；原始响应在 `data/raw/`（不提交）。
- 数据集对数据库层面采用 ODC-BY 1.0；**回答正文的著作权仍归原作者**。本项目只在本地按需获取，不把正文置于 MIT 或再分发。见 [DATA_NOTICE.md](DATA_NOTICE.md)。

## 文件

| 文件 | 内容 |
|---|---|
| `persona.md` | 系统提示源文件（人的可读版） |
| `cordis.patch.yml` | 由 `scripts/build_bundle.py` 从 persona 生成，注册 preset 与插件 |
| `index.js` | preset 内注册 `mocangli_search` / `mocangli_read`；零第三方依赖的 bigram BM25；懒加载语料 |
| `data/manifest.json` | 语料数量、日期范围、来源快照、哈希与最近检查时间（已提交） |
| `data/answers.jsonl` | 1,188 条（1,100 篇回答全文 + 8 篇文章 + 80 条试读节选；本地生成，不提交） |
| `docs/COGNITIVE_MODEL.md` | 认知模型、证据、内部张力与边界 |
| `docs/EVALUATION.md` | 验收记录、限制与复测方法 |
| `docs/UPDATE_PROTOCOL.md` | 发现新回答后的增量评审与迭代流程 |
| `docs/RELEASE.md` | 开源发布、GitHub/npm 发布与安装检查清单 |
| `docs/CHANGELOG.md` | 每次语料/模型修订的日期、原因与变更 |
| `scripts/selftest.mjs` | 无模型自测（结构、语料、引用、检索、读取） |
| `scripts/sync_corpus.py` | 增量同步与 manifest 更新 |
| `scripts/sync_live.py` | 知乎登录态实时增量同步（需要 `requirements-live.txt`） |
| `requirements-live.txt` | 实时同步的可选依赖（固定 `zhihu-toolkit==0.5.0`） |
| `icon.svg` | 原创建模图标（双脑叶 + 节点网络） |
| `LICENSE` | MIT（仅覆盖原创代码、提示词和文档表达） |
| `DATA_NOTICE.md` | 数据版权、署名与使用边界 |

## 开发与重建

在包根目录（本 README 所在目录）运行：

```sh
cd mocangli-brain

# 修改 persona.md 后，重建 cordis.patch.yml
python3 scripts/build_bundle.py

# 无模型自测；没有语料时会验证“未初始化”的友好报错
node scripts/selftest.mjs

# 有语料时做完整校验
node scripts/selftest.mjs --require-data

# 检查/同步新回答（需要网络）
python3 scripts/sync_corpus.py --check
python3 scripts/sync_corpus.py

# 发布前看 npm 会打包什么；应看不到 answers.jsonl/raw
npm pack --dry-run
```

本地目录安装由 DSH 的 bundle 安装器管理；不要手改 profile 的 `package.json` 或 `cordis.patch.yml`。

## 增量迭代

公开数据源更新后，运行 `python3 scripts/sync_corpus.py`：它按 `author_token = 'canglimo'` 拉取最新行，只并入新增或变更的回答，并写入 `data/manifest.json` 与 `data/sync-log.jsonl`。若来源未变，会直接报告 unchanged。

看到 `new > 0` 时，不要只改数量：先读新增回答，判断它们是否提供新论点、反例或旧观点的修正，再按 [docs/UPDATE_PROTOCOL.md](docs/UPDATE_PROTOCOL.md) 决定是否修订 `persona.md` 和 `docs/COGNITIVE_MODEL.md`。改完必须运行 `scripts/build_bundle.py`、`scripts/selftest.mjs`，重载 preset 并记录变更。维护者也可以在 DSH 里设置定时任务，让 agent 定期执行 `scripts/sync_corpus.py --check`。

## 开源发布

本目录已经是可安装的 bundle，并且公开内容与版权受限内容已分开。完整流程、GitHub 地址、npm 发布、版本固定和发布前检查见 [docs/RELEASE.md](docs/RELEASE.md)。

## 设计边界

- 不冒充墨苍离，不编造他的经历或未公开立场。
- 不整段复制原文；检索到引用时用摘要加短引文，并给出处。
- 不把“认知低”“文科”“底层”等变成人身羞辱或诊断标签。
- 不把结构分析变成阴谋论；不把“看穿”当终点；不把悲观当清醒。
- 语料有偏、会过时；事实问题要复核，历史回答只代表作答时的文本。
