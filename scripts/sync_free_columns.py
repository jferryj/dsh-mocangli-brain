#!/usr/bin/env python3
"""Sync free full content inside canglimo's paid Zhihu columns.

Zhihu's member-answers API only gives public previews for
``paid_column_content``. The column-contributions API lists his paid columns,
and each column's /items endpoint exposes an authoritative ``is_free`` flag.
For ``is_free == 1`` items, the full text is in ``paid_info.content``; this
script stores that text (answers and articles) in the local corpus.

It also marks non-free paid-column answers already present in the corpus as
partial previews. Non-free items absent from the corpus are not added.

Usage:
    python3 scripts/sync_free_columns.py --check
    python3 scripts/sync_free_columns.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from urllib.parse import quote

from sync_corpus import (
    AUTHOR,
    AUTHOR_NAME,
    DATA_PATH,
    MANIFEST_PATH,
    append_log,
    build_manifest,
    is_article_row,
    load_corpus,
    now_iso,
    write_corpus,
)

ROOT = Path(__file__).resolve().parent.parent
FREE_SCOPE = "paid_column_free_full"
PREVIEW_SCOPE = "paid_column_free_preview"


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def int_value(value: object) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def author_token(item: dict) -> str:
    return str((item.get("author") or {}).get("url_token") or "")


def fetch_paid_columns() -> list[dict]:
    from zhihu_cli.content.handlers.waterfall import stream_handler

    include = quote("data[*].column.articles_count", safe="")
    url = (
        f"https://www.zhihu.com/api/v4/members/{AUTHOR}/column-contributions"
        f"?include={include}&offset=0&limit=20"
    )
    stream = stream_handler(
        url,
        lambda data: (item for item in data.get("data", [])),
        delay=0,
        skip_app_headers=True,
    )
    columns = {}
    for item in stream:
        column = item.get("column") or {}
        if column.get("column_type") != "paid_column" or not column.get("id"):
            continue
        columns[str(column["id"])] = {
            "id": str(column["id"]),
            "title": str(column.get("title") or ""),
        }
    return list(columns.values())


def fetch_column_items(column_id: str, delay: float = 0.5) -> list[dict]:
    from zhihu_cli.content.handlers.requests import session

    items: list[dict] = []
    offset = 0
    while True:
        for attempt in range(4):
            try:
                response = session.get(
                    f"https://www.zhihu.com/api/v4/columns/{column_id}/items",
                    params={"limit": 20, "offset": offset},
                    timeout=30,
                )
                response.raise_for_status()
                data = response.json()
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(2 * (attempt + 1))
        page = data.get("data") or []
        if not page:
            break
        items.extend(page)
        offset += len(page)
        if (data.get("paging") or {}).get("is_end"):
            break
        time.sleep(delay)
    return items


def html_to_markdown(html: str) -> str:
    from zhihu_cli.content.utils.html2markdown import converter

    return str(converter.convert(html)).strip()


def free_markdown(item: dict) -> str:
    paid = item.get("paid_info") or {}
    html = str(paid.get("content") or item.get("content") or "").strip()
    return html_to_markdown(html) if html else ""


def make_free_row(item: dict, column: dict, content: str) -> dict:
    item_id = str(item.get("id"))
    kind = "article" if item.get("type") == "article" else "answer"
    author = item.get("author") or {}
    row = {
        "id": item_id,
        "question_id": "",
        "question": str(item.get("title") or ""),
        "author": str(author.get("name") or AUTHOR_NAME),
        "author_token": author_token(item) or AUTHOR,
        "vote": int_value(item.get("voteup_count")),
        "favorite": int_value(item.get("favlists_count")) or None,
        "thanks": int_value(item.get("thanks_count")),
        "comment": int_value(item.get("comment_count")),
        "created_time": int_value(item.get("created") or item.get("created_time")),
        "chars": len(content),
        "url": str(item.get("url") or ""),
        "content": content,
        "content_type": kind,
        "content_scope": FREE_SCOPE,
        "is_free": True,
        "is_partial": False,
        "column_id": column["id"],
        "column_title": column["title"],
    }
    if kind == "answer":
        question = item.get("question") or {}
        qid = str(question.get("id") or "")
        row["question_id"] = qid
        row["question"] = str(question.get("title") or item.get("title") or "")
        row["answer_type"] = str(item.get("answer_type") or "paid_column_content")
        row["url"] = str(item.get("url") or f"https://www.zhihu.com/question/{qid}/answer/{item_id}")
    else:
        row["article_type"] = str(item.get("article_type") or "paid_column_content")
        row["url"] = str(item.get("url") or f"https://zhuanlan.zhihu.com/p/{item_id}")
    return row


def apply_free_existing(row: dict, item: dict, column: dict, content: str) -> None:
    row["content"] = content
    row["chars"] = len(content)
    row["content_type"] = "article" if item.get("type") == "article" else "answer"
    row["content_scope"] = FREE_SCOPE
    row["is_free"] = True
    row["is_partial"] = False
    row["column_id"] = column["id"]
    row["column_title"] = column["title"]
    if row["content_type"] == "answer":
        row["answer_type"] = str(item.get("answer_type") or "paid_column_content")
    else:
        row["article_type"] = str(item.get("article_type") or "paid_column_content")


def mark_paid_preview(row: dict, column: dict) -> None:
    row["answer_type"] = "paid_column_content"
    row["content_scope"] = PREVIEW_SCOPE
    row["is_partial"] = True
    row["is_free"] = False
    row["column_id"] = column["id"]
    row["column_title"] = column["title"]
    row["chars"] = len(str(row.get("content") or ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report without writing corpus/manifest")
    parser.add_argument("--qps", type=float, default=0.5, help="request rate cap (default 0.5)")
    args = parser.parse_args()

    try:
        import zhihu_cli
        from zhihu_cli.content.utils.html2markdown import converter  # noqa: F401
    except ImportError:
        fail("缺少可选的 zhihu-toolkit 依赖。请先安装 requirements-live.txt 并完成知乎登录。")

    if not DATA_PATH.exists():
        fail("还没有本地语料。请先运行 python3 scripts/sync_corpus.py，再执行本脚本。")

    previous = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    existing_rows = load_corpus()
    by_id = {str(row["id"]): row for row in existing_rows}

    try:
        zhihu_cli.set_rate_limit(args.qps)
        columns = fetch_paid_columns()
        all_items = []
        seen_ids = set()
        for column in columns:
            for item in fetch_column_items(column["id"], delay=1.0 / max(args.qps, 0.1)):
                item_id = str(item.get("id") or "")
                if not item_id or item_id in seen_ids:
                    continue
                seen_ids.add(item_id)
                all_items.append((column, item))
    except zhihu_cli.AuthError as error:
        fail(f"知乎登录态不可用，请重新运行 `zhihu auth paste`。详情：{error}")
    except zhihu_cli.RateLimitError as error:
        fail(f"知乎拒绝了本次请求（可能是风控或 Cookie 失效）。详情：{error}")
    except zhihu_cli.ZhihuError as error:
        fail(f"知乎请求失败：{type(error).__name__}: {error}")

    added_answers = added_articles = updated_answers = updated_articles = 0
    marked_previews = 0
    free_answers = free_articles = 0
    skipped_non_author = 0
    collisions = []
    changed = False

    for column, item in all_items:
        if author_token(item) not in ("", AUTHOR):
            skipped_non_author += 1
            continue
        item_id = str(item.get("id") or "")
        kind = "article" if item.get("type") == "article" else "answer"
        is_free = int_value(item.get("is_free")) == 1
        if is_free:
            content = free_markdown(item)
            if not content:
                fail(f"免费条目 {item_id} 没有可用的正文。")
            if kind == "article":
                free_articles += 1
            else:
                free_answers += 1
            if item_id in by_id:
                row = by_id[item_id]
                if row.get("content") == content and row.get("content_scope") == FREE_SCOPE and not row.get("is_partial"):
                    continue
                if is_article_row(row) != (kind == "article"):
                    collisions.append(item_id)
                    continue
                apply_free_existing(row, item, column, content)
                changed = True
                if kind == "article":
                    updated_articles += 1
                else:
                    updated_answers += 1
            else:
                row = make_free_row(item, column, content)
                by_id[item_id] = row
                if kind == "article":
                    added_articles += 1
                else:
                    added_answers += 1
                changed = True
        elif kind == "answer" and item_id in by_id:
            row = by_id[item_id]
            if row.get("content_scope") == FREE_SCOPE:
                print(f"warning: {item_id} 现在标为非免费；保留已有全文，请人工复核。", file=sys.stderr)
                continue
            before = (
                row.get("answer_type"), row.get("content_scope"), row.get("is_partial"),
                row.get("is_free"), row.get("column_id"), row.get("column_title"), row.get("chars"),
            )
            mark_paid_preview(row, column)
            after = (
                row.get("answer_type"), row.get("content_scope"), row.get("is_partial"),
                row.get("is_free"), row.get("column_id"), row.get("column_title"), row.get("chars"),
            )
            if before != after:
                marked_previews += 1
                changed = True

    total_items = len(all_items)
    free_total = free_answers + free_articles
    print(f"paid columns: {len(columns)}; items: {total_items}; is_free items: {free_total} ({free_answers} answers + {free_articles} articles)")
    print(f"free added: {added_answers} answers + {added_articles} articles; free updated: {updated_answers} answers + {updated_articles} articles; preview rows marked: {marked_previews}")
    if skipped_non_author:
        print(f"skipped items whose author token is not {AUTHOR}: {skipped_non_author}")
    if collisions:
        fail(f"以下 id 同时是 answer 与 article，无法安全合并：{', '.join(collisions[:5])}")

    if args.check:
        print("check-only: no local files written")
        return

    rows = list(by_id.values())
    previous_sha = previous.get("files", {}).get("answers_jsonl_sha256")
    if changed:
        sha = write_corpus(rows)
        status = "changed"
    else:
        sha = previous_sha or (hashlib.sha256(DATA_PATH.read_bytes()).hexdigest() if DATA_PATH.exists() else None)
        status = "unchanged"

    checked_at = now_iso()
    previous_source = previous.get("source", {})
    manifest = build_manifest(
        rows,
        source_sha=previous_source.get("dataset_sha"),
        source_modified=previous_source.get("dataset_last_modified"),
        author_total=previous.get("counts", {}).get("author_total_answers_at_snapshot"),
        checked_at=checked_at,
        answers_sha=sha,
    )
    manifest["coverage_note"] = previous.get("coverage_note")
    if previous.get("live_sync"):
        manifest["live_sync"] = previous["live_sync"]
    manifest["paid_columns_sync"] = {
        "via": "Zhihu column-contributions + column items API (is_free flag)",
        "last_checked_at": checked_at,
        "column_count": len(columns),
        "columns": columns,
        "items": total_items,
        "free_items": free_total,
        "free_answers": free_answers,
        "free_articles": free_articles,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_log({
        "checked_at": checked_at,
        "source": "zhihu-paid-columns",
        "status": status,
        "column_count": len(columns),
        "items": total_items,
        "free_items": free_total,
        "free_answers": free_answers,
        "free_articles": free_articles,
        "added_free_answers": added_answers,
        "added_free_articles": added_articles,
        "updated_free_answers": updated_answers,
        "updated_free_articles": updated_articles,
        "marked_preview_answer_rows": marked_previews,
        "documents": len(rows),
        "answers": sum(1 for row in rows if not is_article_row(row)),
        "articles": sum(1 for row in rows if is_article_row(row)),
    })
    print(f"{status}: paid-column free content synced; {len(rows)} documents in local corpus.")
    print("next: run build_bundle.py and selftest.mjs after doc/stat updates.")


if __name__ == "__main__":
    main()
