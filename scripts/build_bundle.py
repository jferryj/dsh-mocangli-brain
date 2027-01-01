#!/usr/bin/env python3
"""Regenerate cordis.patch.yml from persona.md.

Run from the package/repository root:
    python3 scripts/build_bundle.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_NAME = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["name"]
MANIFEST_COUNTS = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))["counts"]


def scalar(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return str(value)
    # JSON double-quoted strings are valid YAML double-quoted scalars.
    return json.dumps(str(value), ensure_ascii=False)


def dump(value: object, indent: int = 0) -> list[str]:
    pad = " " * indent
    if isinstance(value, dict):
        lines: list[str] = []
        for key, item in value.items():
            if isinstance(item, dict):
                lines.append(f"{pad}{key}:")
                lines.extend(dump(item, indent + 2))
            elif isinstance(item, list):
                lines.append(f"{pad}{key}:")
                lines.extend(dump(item, indent + 2))
            elif isinstance(item, str) and "\n" in item:
                lines.append(f"{pad}{key}: |-")
                lines.extend(f"{pad}{'  '}{line}" for line in item.rstrip("\n").split("\n"))
            else:
                lines.append(f"{pad}{key}: {scalar(item)}")
        return lines
    if isinstance(value, list):
        lines = []
        for item in value:
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}-")
                lines.extend(dump(item, indent + 2))
            elif isinstance(item, str) and "\n" in item:
                lines.append(f"{pad}- |-")
                lines.extend(f"{pad}{'  '}{line}" for line in item.rstrip("\n").split("\n"))
            else:
                lines.append(f"{pad}- {scalar(item)}")
        return lines
    return [pad + scalar(value)]


def main() -> None:
    persona = (ROOT / "persona.md").read_text(encoding="utf-8").strip() + "\n"
    full_answers = MANIFEST_COUNTS.get("full_answers", MANIFEST_COUNTS["answers"])
    paid_previews = MANIFEST_COUNTS.get("paid_column_free_previews", 0)
    free_articles = MANIFEST_COUNTS.get("paid_column_free_full_articles", 0)
    description = f"从墨苍离 {full_answers:,} 篇公开回答全文提炼的认知操作系统"
    extras = []
    if free_articles:
        extras.append(f"{free_articles} 篇付费专栏免费文章")
    if paid_previews:
        extras.append(f"{paid_previews} 条付费回答试读节选")
    if extras:
        description += "（语料另含" + "、".join(extras) + "）"
    description += "，附两件本地语料检索工具；不是他本人。"
    branch = [
        {
            "insert": [
                {
                    "id": "preset-mocangli-brain",
                    "name": "@deepseek-ai/dsh-agent-preset",
                    "config": {
                        "id": "mocangli-brain",
                        "name": "墨苍离 · 认知模型",
                        "description": description,
                        "order": 20,
                        "plugins": [
                            {
                                "id": "persona",
                                "name": "@deepseek-ai/dsh-persona",
                                "config": {
                                    "prefix": persona,
                                    "complete": True,
                                    "includeRuntimeContext": True,
                                },
                            },
                            {"id": "time-context", "name": "@deepseek-ai/dsh-time-context"},
                            {"id": "mocangli-corpus", "name": PACKAGE_NAME},
                            {"id": "tool-bash", "name": "@deepseek-ai/dsh-tool-bash"},
                            {"id": "tool-fs", "name": "@deepseek-ai/dsh-tool-fs"},
                            {
                                "id": "tool-fs-search",
                                "name": "@deepseek-ai/dsh-tool-fs-search",
                                "config": {"sampleOverCapGlobResults": False},
                            },
                            {"id": "tool-jobs", "name": "@deepseek-ai/dsh-tool-jobs"},
                            {"id": "tool-web", "name": "@deepseek-ai/dsh-tool-web", "config": {"fetch": True}},
                            {
                                "id": "tool-todo",
                                "name": "@deepseek-ai/dsh-tool-todo",
                                "config": {"allowParallelInProgress": True},
                            },
                            {"id": "tool-ask-user", "name": "@deepseek-ai/dsh-tool-ask-user"},
                            {"id": "present", "name": "@deepseek-ai/dsh-tool-present"},
                            {
                                "id": "compaction",
                                "name": "cordis:group",
                                "group": True,
                                "isolate": {
                                    "compaction": True,
                                    "toolResultPruner": True,
                                },
                                "config": [
                                    {"id": "compaction-basic", "name": "@deepseek-ai/dsh-compaction-basic"},
                                    {"id": "command-compact", "name": "@deepseek-ai/dsh-command-compact"},
                                    {
                                        "id": "tool-result-pruner",
                                        "name": "@deepseek-ai/dsh-compaction-tool-result-pruner",
                                        "config": {
                                            "thresholdChars": 12000,
                                            "headChars": 6000,
                                            "tailChars": 1500,
                                        },
                                    },
                                ],
                            },
                        ],
                    },
                }
            ]
        }
    ]
    text = "# Generated by scripts/build_bundle.py from persona.md. Edit persona.md, not this file.\n"
    text += "\n".join(dump(branch)) + "\n"
    (ROOT / "cordis.patch.yml").write_text(text, encoding="utf-8")
    print(f"wrote {ROOT / 'cordis.patch.yml'} ({len(text)} chars)")


if __name__ == "__main__":
    main()
