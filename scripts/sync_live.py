#!/usr/bin/env python3
"""Live-check canglimo's recent Zhihu answers and merge new ones locally.

Prerequisite (optional, once per machine):
    python3 -m pip install -r requirements-live.txt
    zhihu auth paste          # paste a logged-in Cookie header / cURL, then Ctrl-D
    python3 scripts/sync_live.py --check
    python3 scripts/sync_live.py

This uses the MIT-licensed `zhihu-toolkit` (https://github.com/KrisTHL181/zhihu-toolkit)
for authenticated, signed Zhihu requests. It stops at the newest date already in
data/manifest.json (or --since), so later runs only fetch a short recent window.
Login state lives in zhihu-toolkit's own private cache, not in this repository.
New candidates are checked for Zhihu's ``answer_type``. For
``paid_column_content`` rows only the public ``content`` field (the free trial
excerpt) is stored, marked ``content_scope=paid_column_free_preview``. Do not
use ``paid_info.content`` here: it can contain more than the public trial even
when ``has_purchased`` is false.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Scripts live beside sync_corpus.py; direct execution puts this directory on sys.path.
from sync_corpus import (
    DATA_PATH, MANIFEST_PATH, LOG_PATH, TZ, append_log, build_manifest, is_article_row, load_corpus, now_iso, write_corpus,
)

ROOT = Path(__file__).resolve().parent.parent


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def iso_date(seconds: int) -> str:
    return datetime.fromtimestamp(int(seconds), TZ).strftime("%Y-%m-%d")


def fetch_answer_type(answer_id: str) -> str | None:
    """Return Zhihu's answer_type for one answer, or None if it cannot be verified."""
    # zhihu-toolkit's member-answers parser drops answer_type. paid_column_content
    # rows return only a preview even though content_need_truncated is false, so
    # check the answer detail endpoint before treating a new row as full text.
    from zhihu_cli.content.handlers.requests import session

    try:
        response = session.get(
            f"https://www.zhihu.com/api/v4/answers/{answer_id}",
            params={"include": "answer_type"},
            timeout=20,
        )
        response.raise_for_status()
        return str(response.json().get("answer_type") or "") or None
    except Exception:
        return None


def normalize_live_item(item: dict) -> dict | None:
    """Map zhihu-toolkit's full-answer output to this corpus's clean row shape."""
    answer_id = str(item.get("id") or "").strip()
    content = str(item.get("content") or "").strip()
    if not answer_id or not content:
        return None
    if item.get("truncated"):
        return None
    question_id = str(item.get("question_id") or "").strip()
    if not question_id:
        return None
    created = int(item.get("created_time") or 0)
    if created <= 0:
        return None
    author_token = str(item.get("author_token") or "").strip()
    if author_token and author_token != "canglimo":
        return None
    return {
        "id": answer_id,
        "question_id": question_id,
        "question": str(item.get("title") or item.get("question") or ""),
        "author": str(item.get("author") or "墨苍离"),
        "author_token": "canglimo",
        "vote": int(item.get("vote") or 0),
        "favorite": item.get("favorite"),
        "thanks": int(item.get("thanks") or 0),
        "comment": int(item.get("comment") or 0),
        "created_time": created,
        "chars": len(content),
        "url": str(item.get("url") or f"https://www.zhihu.com/question/{question_id}/answer/{answer_id}"),
        "content": content,
    }


def print_new(rows: list[dict], limit: int = 10) -> None:
    for row in sorted(rows, key=lambda r: int(r["created_time"]))[:limit]:
        print(f"  {iso_date(row['created_time'])} · {row['vote']} 赞 · {row['id']} · {row['question'][:80]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch canglimo's latest Zhihu answers with a logged-in zhihu-toolkit session.")
    parser.add_argument("--check", action="store_true", help="report new answers without writing corpus/manifest")
    parser.add_argument("--since", help="YYYY-MM-DD; default is the newest answer date already in data/manifest.json")
    parser.add_argument("--limit", type=int, default=20, help="page size passed to the Zhihu API (default 20)")
    parser.add_argument("--max-pages", type=int, default=None, help="optional page cap; default: until --since")
    parser.add_argument("--qps", type=float, default=0.5, help="request rate cap; default 0.5 (one request every 2s)")
    args = parser.parse_args()

    if not DATA_PATH.exists():
        fail("还没有本地语料。请先运行 python3 scripts/sync_corpus.py，再执行 live 检查。")
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    existing_rows = load_corpus()
    existing_ids = {str(row["id"]) for row in existing_rows}
    since = args.since or manifest.get("counts", {}).get("last_created")
    if not since:
        fail("manifest 没有 last_created；请用 --since YYYY-MM-DD 指定断点。")

    try:
        import zhihu_cli
    except ImportError:
        fail(
            "缺少可选的 zhihu-toolkit 依赖。请运行：\n"
            "  python3 -m pip install -r requirements-live.txt\n"
            "然后在本机终端运行 `zhihu auth paste` 粘贴已登录知乎的 Cookie 或 cURL，再重试。"
        )

    try:
        zhihu_cli.set_rate_limit(args.qps)
        fetched = zhihu_cli.fetch_member_answers(
            "canglimo",
            limit=args.limit,
            since=since,
            include_content=True,
            sort_by="created",
            max_pages=args.max_pages,
            delay=0,
        )
    except zhihu_cli.AuthError as error:
        fail(
            "知乎登录态不可用。请先在本机终端运行 `zhihu auth paste`，"
            "粘贴浏览器 DevTools 里已登录 zhihu.com 请求的完整 Cookie（需含 d_c0 和 z_c0）或 cURL，然后重试。\n"
            f"详情：{error}"
        )
    except zhihu_cli.RateLimitError as error:
        fail(
            "知乎拒绝了这次请求（可能是风控或 Cookie 失效）。确认 Cookie 完整且未过期，稍后重试；"
            "不要把 Cookie 发到聊天里。\n"
            f"详情：{error}"
        )
    except zhihu_cli.ZhihuError as error:
        fail(f"知乎请求失败：{type(error).__name__}: {error}")

    fetched = list(fetched)
    normalized = []
    skipped = 0
    for item in fetched:
        row = normalize_live_item(item)
        if row is None:
            skipped += 1
        else:
            normalized.append(row)
    by_id = {row["id"]: row for row in normalized}
    candidates = [row for row in by_id.values() if row["id"] not in existing_ids]

    full_new_rows = []
    preview_new_rows = []
    unverified_ids = []
    unknown_types = []
    for row in candidates:
        kind = fetch_answer_type(row["id"])
        if kind is None:
            unverified_ids.append(row["id"])
        elif kind == "paid_column_content":
            row["answer_type"] = "paid_column_content"
            row["content_scope"] = "paid_column_free_preview"
            row["is_partial"] = True
            preview_new_rows.append(row)
        elif kind == "normal":
            full_new_rows.append(row)
        else:
            unknown_types.append((row["id"], kind))
    if unverified_ids:
        fail(
            "无法核对以下新回答的 answer_type；"
            f"本次未写入语料，请稍后重试：{', '.join(unverified_ids[:5])}"
        )
    if unknown_types:
        fail(
            "遇到无法识别的 answer_type，本次未写入语料（避免把付费正文当免费内容）："
            + ", ".join(f"{answer_id}={kind}" for answer_id, kind in unknown_types[:5])
        )
    new_rows = full_new_rows + preview_new_rows

    print(f"zhihu live: since={since} fetched={len(fetched)} valid={len(normalized)} skipped={skipped}")
    print(f"new full answers: {len(full_new_rows)}")
    if full_new_rows:
        print_new(full_new_rows)
    if preview_new_rows:
        print(f"new paid-column free previews: {len(preview_new_rows)} (stored as excerpts, not full text)")
        print_new(preview_new_rows)

    if args.check:
        print("check-only: no local files written")
        return

    if not new_rows:
        append_log({"checked_at": now_iso(), "source": "zhihu-live", "status": "unchanged", "since": since,
                    "fetched": len(fetched), "new_ids": [], "new_full_ids": [], "new_paid_preview_ids": [],
                    "documents": len(existing_rows),
                    "answers": sum(1 for row in existing_rows if not is_article_row(row)),
                    "articles": sum(1 for row in existing_rows if is_article_row(row))})
        print("没有可并入的新回答；本地语料不变。")
        return

    merged = existing_rows + new_rows
    new_sha = write_corpus(merged)
    previous_source = manifest.get("source", {})
    checked_at = now_iso()
    live_total = None
    try:
        profile = zhihu_cli.fetch_member_profile("canglimo")
        live_total = int(profile.get("answer_count") or 0) or None
    except Exception:
        pass
    updated = build_manifest(
        merged,
        source_sha=previous_source.get("dataset_sha"),
        source_modified=previous_source.get("dataset_last_modified"),
        author_total=manifest.get("counts", {}).get("author_total_answers_at_snapshot"),
        checked_at=checked_at,
        answers_sha=new_sha,
    )
    newest = max(int(row["created_time"]) for row in merged)
    updated["coverage_note"] = (
        "Starts from the public-dataset high-engagement subset and adds new answers fetched live from Zhihu; "
        "not the author's complete archive."
    )
    updated["live_sync"] = {
        "via": "zhihu-toolkit authenticated member-answers API",
        "last_checked_at": checked_at,
        "since": since,
        "fetched": len(fetched),
        "new_answers": len(full_new_rows),
        "new_paid_previews": len(preview_new_rows),
        "newest_created": iso_date(newest),
        "author_total_answers_at_check": live_total,
    }
    if manifest.get("paid_columns_sync"):
        updated["paid_columns_sync"] = manifest["paid_columns_sync"]
    MANIFEST_PATH.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_log({"checked_at": checked_at, "source": "zhihu-live", "status": "changed", "since": since,
                "fetched": len(fetched), "new_ids": sorted(row["id"] for row in new_rows),
                "new_full_ids": sorted(row["id"] for row in full_new_rows),
                "new_paid_preview_ids": sorted(row["id"] for row in preview_new_rows),
                "documents": len(merged),
                "answers": sum(1 for row in merged if not is_article_row(row)),
                "articles": sum(1 for row in merged if is_article_row(row))})
    print(f"已写入：{len(merged)} 条（本次 +{len(new_rows)}），manifest 已更新。")
    print("next: 按 docs/UPDATE_PROTOCOL.md 评审新内容；需要时更新 persona/docs/统计，再 build + selftest。")


if __name__ == "__main__":
    main()
