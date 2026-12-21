#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Count Chinese characters and non-space characters in a draft or content JSON.

Usage:
    python count_chars.py --file content.json --max 500
    python count_chars.py --file draft.md --max 1000
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def strip_markup(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^>\s?", "", text, flags=re.M)
    return text


def count(text: str) -> dict:
    text = strip_markup(text)
    return {
        "cn": len(re.findall(r"[\u4e00-\u9fff]", text)),
        "chars": len(re.sub(r"\s", "", text)),
    }


def block_text(block: dict) -> str:
    kind = block.get("type")
    if kind in ("p", "keyline", "note"):
        return str(block.get("text", ""))
    if kind == "h2":
        return f"{block.get('number', '')} {block.get('title', '')}"
    if kind == "bullets":
        return "\n".join(str(x) for x in block.get("items", []))
    if kind == "box":
        return "\n".join([str(block.get("title", ""))] + [str(x) for x in block.get("lines", [])])
    if kind == "dialogue":
        return "\n".join(
            f"{turn.get('who', '')}：{turn.get('text', '')}"
            for turn in block.get("turns", [])
            if isinstance(turn, dict)
        )
    if kind == "image":
        return str(block.get("caption", ""))
    return ""


def count_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    meta = data.get("meta", {})
    blocks = data.get("blocks", [])
    body_parts = [str(meta.get("kicker", "")), str(meta.get("title", "")), str(meta.get("subtitle", "")), str(meta.get("byline", ""))]
    captions: list[str] = []
    for block in blocks:
        if block.get("type") == "image":
            captions.append(str(block.get("caption", "")))
        else:
            body_parts.append(block_text(block))
    body = count("\n".join(body_parts))
    caption = count("\n".join(captions))
    visible = count("\n".join(body_parts + captions))
    return {"body": body, "captions": caption, "visible": visible}


def count_markdown(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    body_lines = []
    visible_lines = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("![") and "](" in stripped:
            continue
        visible_lines.append(stripped)
        if stripped.startswith("*") and stripped.endswith("*") and not stripped.startswith("**"):
            continue
        body_lines.append(stripped)
    body = count("\n".join(body_lines))
    visible = count("\n".join(visible_lines))
    return {"body": body, "visible": visible}


def main() -> int:
    parser = argparse.ArgumentParser(description="Count characters in a content JSON or Markdown draft.")
    parser.add_argument("--file", required=True, help="Content JSON or Markdown file")
    parser.add_argument("--max", type=int, help="If set, return exit code 1 when visible characters exceed this limit")
    args = parser.parse_args()

    path = Path(args.file)
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        return 2
    report = count_json(path) if path.suffix.lower() == ".json" else count_markdown(path)
    report["file"] = str(path)
    over = False
    if args.max is not None:
        over = report["visible"]["chars"] > args.max
        report["max"] = args.max
        report["over_limit"] = over
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 1 if over else 0


if __name__ == "__main__":
    raise SystemExit(main())
