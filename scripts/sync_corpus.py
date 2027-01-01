#!/usr/bin/env python3
"""Incrementally sync canglimo's answers from the public Zhihu QA dataset.

Usage (from the package/repository root):
    python3 scripts/sync_corpus.py             # check; merge any new answers
    python3 scripts/sync_corpus.py --check     # check only, never write corpus
    python3 scripts/sync_corpus.py --force     # refetch even if metadata is unchanged

The script is intentionally mechanical: it updates the corpus and manifest and
reports which answers are new or changed. It does not rewrite the cognitive
model; after new material arrives, review it and revise persona/docs by hand.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

DATASET = "KrisTHL181/zhihu-qa"
AUTHOR = "canglimo"
AUTHOR_NAME = "墨苍离"
FILTER_URL = "https://datasets-server.huggingface.co/filter"
META_URL = f"https://huggingface.co/api/datasets/{DATASET}"
ROOT = Path(__file__).resolve().parent.parent
TZ = ZoneInfo("Asia/Shanghai")
DATA_PATH = ROOT / "data" / "answers.jsonl"
MANIFEST_PATH = ROOT / "data" / "manifest.json"
RAW_PATH = ROOT / "data" / "raw" / "zhihu-qa-canglimo.raw.json"
LOG_PATH = ROOT / "data" / "sync-log.jsonl"


def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def get_dataset_meta(session: requests.Session) -> dict:
    for attempt in range(1, 6):
        try:
            r = session.get(META_URL, timeout=60)
            r.raise_for_status()
            data = r.json()
            return {"sha": data.get("sha"), "lastModified": data.get("lastModified")}
        except Exception:
            if attempt == 5:
                raise
            time.sleep(2 * attempt)
    raise AssertionError("unreachable")


def get_page(session: requests.Session, offset: int, length: int) -> dict:
    params = {
        "dataset": DATASET,
        "config": "default",
        "split": "train",
        "where": '"author_token"=\'canglimo\'',
        "offset": offset,
        "length": length,
    }
    for attempt in range(1, 7):
        try:
            response = session.get(FILTER_URL, params=params, timeout=120)
            response.raise_for_status()
            data = response.json()
            if "rows" not in data:
                raise RuntimeError(f"Unexpected viewer response: {str(data)[:500]}")
            return data
        except Exception:
            if attempt == 6:
                raise
            time.sleep(2 * attempt)
    raise AssertionError("unreachable")


def get_author_total(session: requests.Session) -> int | None:
    params = {
        "dataset": DATASET,
        "config": "authors",
        "split": "train",
        "where": f'"url_token"=\'{AUTHOR}\'',
        "offset": 0,
        "length": 10,
    }
    try:
        response = session.get(FILTER_URL, params=params, timeout=60)
        response.raise_for_status()
        rows = response.json().get("rows", [])
        return int(rows[0]["row"]["totals"]) if rows else None
    except Exception as exc:  # a missing count must not prevent a corpus sync
        print(f"warning: could not read author total: {exc}", file=sys.stderr)
        return None


def fetch_rows(session: requests.Session) -> tuple[list[dict], int]:
    first = get_page(session, 0, 100)
    total = int(first["num_rows_total"])
    rows = [item["row"] for item in first["rows"]]
    print(f"filter reports {total}; fetched {len(rows)}")
    offset = len(rows)
    while offset < total:
        page = get_page(session, offset, 100)
        page_rows = [item["row"] for item in page["rows"]]
        if not page_rows:
            raise RuntimeError(f"empty page at offset {offset} before total {total}")
        rows.extend(page_rows)
        offset += len(page_rows)
        print(f"fetched {offset}/{total}")
    unique = {str(row["id"]): row for row in rows}
    return list(unique.values()), total


def clean_row(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "question_id": str(row.get("question_id") or ""),
        "question": row.get("question_title") or "",
        "author": row.get("author_name") or AUTHOR_NAME,
        "author_token": row.get("author_token") or AUTHOR,
        "vote": row.get("vote"),
        "favorite": row.get("favorite"),
        "thanks": row.get("thanks"),
        "comment": row.get("comment"),
        "created_time": row["created_time"],
        "chars": row.get("chars"),
        "url": row.get("url") or "",
        "content": row.get("content") or "",
    }


def load_corpus() -> list[dict]:
    if not DATA_PATH.exists():
        return []
    return [json.loads(line) for line in DATA_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_corpus(rows: list[dict]) -> str:
    rows = sorted(rows, key=lambda r: (-int(r.get("vote") or 0), int(r.get("created_time") or 0)))
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with DATA_PATH.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()


def is_article_row(row: dict) -> bool:
    return row.get("content_type") == "article"


def is_partial_row(row: dict) -> bool:
    return row.get("content_scope") == "paid_column_free_preview" or row.get("is_partial") is True


def build_manifest(rows: list[dict], *, source_sha: str | None, source_modified: str | None,
                   author_total: int | None, checked_at: str, answers_sha: str | None = None) -> dict:
    timestamps = [int(r["created_time"]) for r in rows if r.get("created_time")]
    answer_rows = [r for r in rows if not is_article_row(r)]
    article_rows = [r for r in rows if is_article_row(r)]
    partial_rows = [r for r in rows if is_partial_row(r)]
    return {
        "version": 1,
        "author": {"name": AUTHOR_NAME, "url_token": AUTHOR, "url": "https://www.zhihu.com/people/canglimo"},
        "source": {
            "dataset": DATASET,
            "url": f"https://huggingface.co/datasets/{DATASET}",
            "dataset_sha": source_sha,
            "dataset_last_modified": source_modified,
            "captured_via": "datasets-server /filter on author_token",
            "license": "ODC-BY 1.0 (database); answer text copyright remains with its author",
        },
        "counts": {
            "documents": len(rows),
            "answers": len(answer_rows),
            "articles": len(article_rows),
            "full_answers": len([r for r in answer_rows if not is_partial_row(r)]),
            "full_articles": len([r for r in article_rows if not is_partial_row(r)]),
            "full_documents": len(rows) - len(partial_rows),
            "paid_column_free_previews": len(partial_rows),
            "paid_column_free_full_answers": len([r for r in answer_rows if r.get("content_scope") == "paid_column_free_full"]),
            "paid_column_free_full_articles": len([r for r in article_rows if r.get("content_scope") == "paid_column_free_full"]),
            "unique_questions": len({r.get("question_id") for r in answer_rows}),
            "chars": sum(len(r.get("content") or "") for r in rows),
            "votes": sum(int(r.get("vote") or 0) for r in rows),
            "first_created": datetime.fromtimestamp(min(timestamps), TZ).strftime("%Y-%m-%d") if timestamps else None,
            "last_created": datetime.fromtimestamp(max(timestamps), TZ).strftime("%Y-%m-%d") if timestamps else None,
            "author_total_answers_at_snapshot": author_total,
        },
        "coverage_note": "Public-dataset subset: high-engagement answers only, with dataset collection filters and time bias; not the author's complete archive.",
        "files": {"answers_jsonl_sha256": answers_sha},
        "last_checked_at": checked_at,
    }


def append_log(record: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="only report whether the public corpus changed")
    parser.add_argument("--force", action="store_true", help="ignore the dataset metadata cache and refetch")
    args = parser.parse_args()

    session = requests.Session()
    session.headers.update({"User-Agent": "dsh-mocangli-research/2.0"})
    meta = get_dataset_meta(session)
    previous_manifest = json.loads(MANIFEST_PATH.read_text()) if MANIFEST_PATH.exists() else {}
    existing_rows = load_corpus()
    existing = {str(r["id"]): r for r in existing_rows}

    if (
        not args.force
        and existing_rows
        and previous_manifest.get("source", {}).get("dataset_sha") == meta.get("sha")
        and previous_manifest.get("source", {}).get("dataset_last_modified") == meta.get("lastModified")
        and len(existing_rows) == previous_manifest.get("counts", {}).get("documents", previous_manifest.get("counts", {}).get("answers"))
    ):
        msg = "source metadata unchanged since last sync; no new answers to fetch"
        print(msg)
        if not args.check:
            previous_manifest["last_checked_at"] = now_iso()
            MANIFEST_PATH.write_text(json.dumps(previous_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            append_log({"checked_at": now_iso(), "dataset_sha": meta.get("sha"), "status": "unchanged", "new_ids": [], "changed_ids": [],
                        "documents": len(existing_rows),
                        "answers": sum(1 for row in existing_rows if not is_article_row(row)),
                        "articles": sum(1 for row in existing_rows if is_article_row(row))})
        return

    fetched, reported_total = fetch_rows(session)
    current = {str(row["id"]): clean_row(row) for row in fetched}
    protected = {
        key: row for key, row in existing.items()
        if is_article_row(row) or row.get("content_scope") in ("paid_column_free_full", "paid_column_free_preview") or row.get("is_partial") is True
    }
    new_ids = sorted(set(current) - set(existing))
    changed_ids = sorted(key for key in set(current) & set(existing) if key not in protected and current[key] != existing[key])
    retained_only = sorted(set(existing) - set(current))
    print(f"new: {len(new_ids)} · changed: {len(changed_ids)} · absent-from-latest: {len(retained_only)}")

    if new_ids[:5]:
        print("new ids:", ", ".join(new_ids[:5]))
        for key in new_ids[:5]:
            row = current[key]
            print(f"  {row['id']} · {row['question'][:70]}")

    if retained_only:
        print("retaining prior local copies for ids absent from the latest viewer result:", ", ".join(retained_only[:10]))

    if args.check:
        print("check-only: no local files written")
        return

    merged = dict(existing)
    for key, row in current.items():
        if key not in protected:  # keep enriched free-column rows: newest metadata wins otherwise
            merged[key] = row
    rows = list(merged.values())
    if new_ids or changed_ids:
        corpus_sha = write_corpus(rows)
        status = "changed"
    else:
        status = "unchanged"
        manifest_sha = previous_manifest.get("files", {}).get("answers_jsonl_sha256")
        corpus_sha = manifest_sha or hashlib.sha256(DATA_PATH.read_bytes()).hexdigest() if DATA_PATH.exists() else None
        # Keep all keys; no data rewrite when nothing changed.

    checked_at = now_iso()
    author_total = get_author_total(session)
    manifest = build_manifest(rows, source_sha=meta.get("sha"), source_modified=meta.get("lastModified"),
                              author_total=author_total, checked_at=checked_at, answers_sha=corpus_sha)
    if "live_sync" in previous_manifest:
        manifest["live_sync"] = previous_manifest["live_sync"]
    if "paid_columns_sync" in previous_manifest:
        manifest["paid_columns_sync"] = previous_manifest["paid_columns_sync"]
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    RAW_PATH.write_text(json.dumps({
        "source": f"https://huggingface.co/datasets/{DATASET}",
        "source_api": FILTER_URL,
        "filter": "author_token = 'canglimo'",
        "fetched_at": checked_at,
        "dataset_sha": meta.get("sha"),
        "dataset_last_modified": meta.get("lastModified"),
        "reported_rows": reported_total,
        "rows": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    append_log({"checked_at": checked_at, "dataset_sha": meta.get("sha"), "status": status,
                "new_ids": new_ids, "changed_ids": changed_ids, "retained_only": retained_only,
                "documents": len(rows),
                "answers": sum(1 for row in rows if not is_article_row(row)),
                "articles": sum(1 for row in rows if is_article_row(row))})
    print(f"{status}: wrote {len(rows)} answers and manifest ({checked_at})")
    print("next: if new/changed > 0, review the new material and revise persona/docs; else nothing else to do")


if __name__ == "__main__":
    main()
