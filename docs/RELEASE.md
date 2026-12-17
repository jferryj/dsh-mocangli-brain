# 开源发布与安装

本目录 `mocangli-brain/` 本身就是可安装的 DSH bundle 根目录。**不要从它的父目录执行 `git add .`**：父目录的 `research/raw/` 里可能留有完整回答正文，不应提交。

## 发布前检查

```sh
cd mocangli-brain
node scripts/selftest.mjs --require-data
python3 scripts/sync_corpus.py --check
git status --short              # 初始化 git 后，不应出现 data/answers.jsonl / data/raw / data/sync-log.jsonl
npm pack --dry-run             # 打包清单不应含 answers.jsonl、raw 或 .git
```

应确认：

- `data/answers.jsonl`、`data/raw/`、`data/sync-log.jsonl`、`node_modules/` 都在 `.gitignore` 中。
- `package.json` 的 `private` 为 `false`，`license` 为 `MIT`，`name` 是 `dsh-mocangli-brain`。
- `engines.dsh` 是 `^0.3.0-rc.3`（从当前 DSH 版本得出；DSH 升级后请按新版本重新验证）。
- `DATA_NOTICE.md` 保留原作者、数据集来源、ODC-BY 和“正文著作权仍归原作者”的说明。
- README 写明非官方、不代表作者、不得把回答正文再分发。

## 发到 GitHub

如果是在当前这份工作区继续：`mocangli-brain/` 已经做过 `git init` 和首个 commit，请先用 `git log --oneline` 确认；已经提交过就跳过下面的 `git init` / `git add` / `git commit`，直接建远端并 `git push`。

在 GitHub 上新建空仓库（例如 `dsh-mocangli-brain`，公开）。如果已安装并登录 `gh`，可以在 `mocangli-brain/` 里执行：

```sh
git init -b main
git add .
git status --short
git commit -m "Initial release: Mocangli cognitive model for DSH"
gh repo create dsh-mocangli-brain --public --source=. --remote=origin --push
```

没有 `gh` 的话，在 GitHub 网页新建仓库后：

```sh
git remote add origin https://github.com/<OWNER>/dsh-mocangli-brain.git
git push -u origin main
```

发布后，把 README 和 `package.json` 中未来可能写到的 `<OWNER>` 换成实际 GitHub 用户名。别人用 DSH 安装的目标就是：

```text
https://github.com/<OWNER>/dsh-mocangli-brain
```

要固定一个版本，用 `git rev-parse HEAD` 取得 40 位 SHA，并给出：

```text
https://github.com/<OWNER>/dsh-mocangli-brain#<SHA>
```

Git 安装的 `update` 只支持这种完整 commit 固定的来源；只写分支/tag 能装，但不能走 `updateBundle` 的 Git 更新路径。

## 发到 npm

npm 包名 `dsh-mocangli-brain` 当前在公共 npm 上未被占用（发布前可再确认一次：`npm view dsh-mocangli-brain` 应返回 404）。如果已被占用，改 `package.json` 的 `name` 并用新包名发布。

```sh
npm login
npm publish --access public
```

`files` 使用白名单，只包含 `index.js`、`cordis.patch.yml`、`persona.md`、`data/manifest.json`、`docs`、`locale`、`scripts`、`icon.svg`、README、LICENSE、DATA_NOTICE。发布前后都运行 `npm pack --dry-run` 核对，不能把语料正文发到 npm。

别人装 npm 版本时，在 DSH **Plugins → Add plugin** 填：

```text
dsh-mocangli-brain
```

已发布新版本时，用 `npm version patch`（或 minor/major）后再 `npm publish --access public`。让 DSH 的 plugin manager 更新或重新安装。Git 安装不会自动换成 npm 渠道；确认没问题后可让用户卸载后重装。

## 安装后让用户初始化语料

公开包**不带回答正文**。安装后运行：

```sh
cd "$DSH_PROFILE_DIR/node_modules/dsh-mocangli-brain"
python3 -m pip install requests
python3 scripts/sync_corpus.py
```

`$DSH_PROFILE_DIR` 是 DSH 注入 shell 的变量（Desktop 通常是 `~/.dsh/profiles/desktop`）。如果找不到，直接在 DSH 会话里让 agent 运行包内的 `scripts/sync_corpus.py` 也可以。同步写入 `data/answers.jsonl` 后**不需要重启**，检索工具会懒加载。

如脚本提示网络失败，重试即可；数据源元数据不变时再次运行会直接报告 unchanged。脚本不会自动修改认知模型。

## 这个仓库的许可边界

- `LICENSE`（MIT）覆盖原创代码、提示词组织、研究/分析文档和脚本。
- 原知乎回答、问题标题内容及其他第三方权利不在 MIT 范围；`data/answers.jsonl` 不进仓库也不进 npm 包。
- 使用者需自行评估从公开数据集拉取与使用是否合规。不要把完整回答重新发到公开仓库或用于未经许可的训练/商业分发。
- 如作者或权利人提出异议，应停止分发相应来源、下线项目或改名调整；README 已写明非官方、不代表作者。

本项目不是法律意见。要在公司/商业场景或大规模公开服务中使用，请先让合规/法务确认。
