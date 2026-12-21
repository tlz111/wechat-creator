#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fetch WeChat public-account articles as text, JSON, and local images.

Usage:
    python fetch_wechat.py --out wechat-creator-output/2026-12-20 https://mp.weixin.qq.com/s/...
    python fetch_wechat.py --out account-archive --follow-previous --max-articles 120 --no-images https://mp.weixin.qq.com/s/...

The script uses the same public mobile endpoint a phone browser uses. It does
not solve or bypass WeChat's interactive verification page; when WeChat returns
that page, pass the article text manually or retry from a network where the
link opens normally.

--follow-previous walks the article page's pre_article_link. That link usually
points to the previous post in the same collection/album, so it is a reliable
way to archive a series, but it is not a guarantee that every post on an
account is reachable. The profile's full history may require a WeChat client
session.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import gzip
import io
import json
import re
import ssl
import sys
import time
import urllib.request
import zlib
from html import unescape
from pathlib import Path

try:
    from lxml import html as LH
except Exception as error:  # pragma: no cover - dependency check
    print("fetch_wechat.py requires lxml (install lxml or use the DSH bundled Python).", file=sys.stderr)
    print(f"Import error: {error}", file=sys.stderr)
    raise SystemExit(2)

try:
    from PIL import Image
except Exception:
    Image = None

UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
IMG_CTX = ssl.create_default_context()
IMG_CTX.check_hostname = False
IMG_CTX.verify_mode = ssl.CERT_NONE


def fetch_bytes(url: str, timeout: int, referer: str | None = None) -> tuple[bytes, str, str]:
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
        # WeChat article HTML is ~4 MB uncompressed. Gzip cuts the transfer to
        # roughly a quarter and makes long archive walks much less likely to
        # trip the public endpoint's rate limit.
        "Accept-Encoding": "gzip, deflate",
    }
    if referer:
        headers["Referer"] = referer
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout, context=CTX) as response:
        data = response.read()
        encoding = (response.headers.get("Content-Encoding") or "").lower()
        if encoding == "gzip":
            data = gzip.decompress(data)
        elif encoding == "deflate":
            data = zlib.decompress(data)
        return data, response.geturl(), response.headers.get("Content-Type", "")


def detect_encoding(raw: bytes) -> str:
    head = raw[:3000].decode("ascii", errors="ignore").lower()
    match = re.search(r'charset=["\']?([\w-]+)', head)
    if match and "gb" in match.group(1).lower():
        return "gbk"
    return "utf-8"


def extract_time(text: str) -> str:
    match = re.search(r'var ct\s*=\s*["\']?(\d{9,})', text)
    if match:
        return _dt.datetime.fromtimestamp(int(match.group(1))).strftime("%Y-%m-%d %H:%M")
    match = re.search(r'publish_time["\']?%3A(\d{9,})|"publish_time":(\d{9,})', text)
    if match:
        return _dt.datetime.fromtimestamp(int(match.group(1) or match.group(2))).strftime("%Y-%m-%d %H:%M")
    return ""


def parse_article(raw: bytes, final_url: str) -> dict:
    encoding = detect_encoding(raw)
    text = raw.decode(encoding, errors="replace")
    if "环境异常" in text or "wappoc_appmsgcaptcha" in final_url:
        raise RuntimeError("WeChat returned a verification page; paste the article text or retry later.")

    doc = LH.fromstring(text)

    def node_text(node) -> str:
        return re.sub(r"\s+", " ", node.text_content() or "").strip() if node is not None else ""

    title_node = doc.xpath('//*[@id="activity-name"]')
    title = node_text(title_node[0]) if title_node else ""
    if not title:
        match = re.search(r'og:title" content="([^"]*)"', text)
        title = unescape(match.group(1)) if match else ""

    nickname_node = doc.xpath('//*[@id="js_name"]')
    nickname = node_text(nickname_node[0]) if nickname_node else ""
    if not nickname:
        match = re.search(r'var nickname = ["\']([^"\']*)["\']', text)
        nickname = unescape(match.group(1)) if match else ""

    content_nodes = doc.xpath('//*[@id="js_content"]')
    content_el = content_nodes[0] if content_nodes else None
    lines: list[str] = []
    images: list[str] = []
    image_index: dict[str, int] = {}

    if content_el is not None:
        for bad in content_el.xpath(".//script|.//style|.//noscript"):
            bad.getparent().remove(bad)
        for img in content_el.xpath(".//img"):
            src = img.get("data-src") or img.get("src") or ""
            if not src:
                img.getparent().remove(img)
                continue
            if src not in image_index:
                images.append(src)
                image_index[src] = len(images)
            marker = LH.Element("p")
            marker.text = f"\n[[IMG:{image_index[src]}]]\n"
            img.getparent().replace(img, marker)
        for line in content_el.text_content().splitlines():
            cleaned = re.sub(r"\s+", " ", line).strip()
            if cleaned:
                lines.append(cleaned)

    return {
        "title": title,
        "nickname": nickname,
        "publish_time": extract_time(text),
        "content": "\n".join(lines),
        "images": images,
        "previous_url": extract_previous_link(text),
    }


def extract_previous_link(text: str) -> str:
    """Return the previous article URL declared by a WeChat article page."""
    match = re.search(r"pre_article_link\s*:\s*['\"]([^'\"]*)['\"]", text)
    if not match:
        return ""
    value = (
        match.group(1)
        .replace("\\x26amp;", "&")
        .replace("\\x26", "&")
        .replace("\\u0026", "&")
        .replace("\\x3d", "=")
        .replace("\\x3f", "?")
    )
    value = unescape(value)
    if value.startswith("http://mp.weixin.qq.com/"):
        value = "https://mp.weixin.qq.com/" + value[len("http://mp.weixin.qq.com/") :]
    return value


def fetch_with_retries(
    url: str, timeout: int, referer: str | None = None, retries: int = 3
) -> tuple[bytes, str, str]:
    """Fetch one page, retrying transient TLS/connection failures."""
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            return fetch_bytes(url, timeout, referer=referer)
        except Exception as error:  # noqa: BLE001 - report the final failure
            last_error = error
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    if last_error is None:
        raise RuntimeError("fetch failed without an error")
    raise last_error  # type: ignore[misc]


def normalize_image(data: bytes, content_type: str, destination: Path) -> tuple[Path | None, str | None]:
    content_type = (content_type or "").lower()
    if "text/html" in content_type or "application/json" in content_type:
        return None, f"unexpected image content type: {content_type}"

    if Image is not None and ("webp" in content_type or "gif" in content_type or "avif" in content_type):
        try:
            image = Image.open(io.BytesIO(data))
            image.seek(0)
            has_alpha = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
            image = image.convert("RGBA" if has_alpha else "RGB")
            if has_alpha:
                path = destination.with_suffix(".png")
                image.save(path, "PNG")
            else:
                path = destination.with_suffix(".jpg")
                image.save(path, "JPEG", quality=92)
            return path, None
        except Exception as error:
            return None, f"image conversion failed: {error}"

    if "png" in content_type:
        path = destination.with_suffix(".png")
    elif "jpeg" in content_type or "jpg" in content_type:
        path = destination.with_suffix(".jpg")
    elif Image is not None:
        try:
            image = Image.open(io.BytesIO(data))
            image.seek(0)
            if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
                path = destination.with_suffix(".png")
                image.convert("RGBA").save(path, "PNG")
            else:
                path = destination.with_suffix(".jpg")
                image.convert("RGB").save(path, "JPEG", quality=92)
            return path, None
        except Exception:
            path = destination.with_suffix(".jpg")
    else:
        path = destination.with_suffix(".jpg")
    path.write_bytes(data)
    return path, None


def download_images(urls: list[str], folder: Path, timeout: int) -> list[dict]:
    folder.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    for index, url in enumerate(urls, 1):
        result = {"index": index, "url": url, "local": None, "error": None}
        try:
            clean = url.split("#", 1)[0]
            data, _final, content_type = fetch_bytes(clean, timeout, referer="https://mp.weixin.qq.com/")
            path, error = normalize_image(data, content_type, folder / f"{index:02d}")
            if error:
                result["error"] = error
            elif path is not None:
                result["local"] = path.relative_to(folder.parent.parent).as_posix()
        except Exception as error:
            result["error"] = f"{type(error).__name__}: {error}"
        results.append(result)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch WeChat articles and images into a local folder.")
    parser.add_argument("urls", nargs="+", help="mp.weixin.qq.com article URLs")
    parser.add_argument("--out", default="wechat-creator-output", help="Output folder")
    parser.add_argument("--timeout", type=int, default=40, help="Network timeout in seconds")
    parser.add_argument("--no-images", action="store_true", help="Do not download article images")
    parser.add_argument(
        "--follow-previous",
        action="store_true",
        help="Also fetch each page's pre_article_link (usually the previous post in a collection)",
    )
    parser.add_argument(
        "--max-articles",
        type=int,
        default=100,
        help="Safety limit when following previous links; 0 means no limit",
    )
    parser.add_argument("--delay", type=float, default=0.4, help="Seconds to wait between pages")
    args = parser.parse_args()

    out = Path(args.out).resolve()
    articles_dir = out / "articles"
    articles_dir.mkdir(parents=True, exist_ok=True)

    summaries: list[dict] = []
    failures = 0
    pending = list(args.urls)
    seen: set[str] = set()
    index = 0
    limit = args.max_articles if args.max_articles > 0 else None
    while pending and (limit is None or index < limit):
        url = pending.pop(0)
        canonical = url.split("#", 1)[0]
        if canonical in seen:
            continue
        seen.add(canonical)
        index += 1
        summary = {
            "index": index,
            "url": url,
            "title": "",
            "nickname": "",
            "publish_time": "",
            "article": f"articles/{index:02d}.json",
            "text": f"articles/{index:02d}.txt",
            "content_chars": 0,
            "image_count": 0,
            "error": None,
        }
        try:
            raw, final_url, _content_type = fetch_with_retries(url, args.timeout)
            parsed = parse_article(raw, final_url)
            image_results: list[dict] = []
            if not args.no_images and parsed["images"]:
                image_results = download_images(parsed["images"], out / "images" / f"{index:02d}", args.timeout)
            else:
                image_results = [
                    {"index": i, "url": image_url, "local": None, "error": None}
                    for i, image_url in enumerate(parsed["images"], 1)
                ]

            article = {
                "index": index,
                "url": url,
                "final_url": final_url,
                "title": parsed["title"],
                "nickname": parsed["nickname"],
                "publish_time": parsed["publish_time"],
                "content": parsed["content"],
                "images": image_results,
                "previous_url": parsed["previous_url"],
            }
            (articles_dir / f"{index:02d}.json").write_text(
                json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            text_lines = [
                f"Title: {parsed['title']}",
                f"Account: {parsed['nickname']}",
                f"Published: {parsed['publish_time']}",
                f"URL: {url}",
                f"Previous: {parsed['previous_url']}",
                "",
                parsed["content"],
                "",
                "==== Images ====",
            ]
            for image in image_results:
                local = image.get("local") or "(not downloaded)"
                error = f" error={image['error']}" if image.get("error") else ""
                text_lines.append(f"[{image['index']}] {image['url']} -> {local}{error}")
            (articles_dir / f"{index:02d}.txt").write_text("\n".join(text_lines), encoding="utf-8")

            summary.update(
                {
                    "title": parsed["title"],
                    "nickname": parsed["nickname"],
                    "publish_time": parsed["publish_time"],
                    "content_chars": len(parsed["content"]),
                    "image_count": len(image_results),
                    "previous_url": parsed["previous_url"],
                }
            )
        except Exception as error:
            failures += 1
            summary["error"] = f"{type(error).__name__}: {error}"
        summaries.append(summary)
        if args.follow_previous and summary.get("previous_url"):
            next_url = str(summary["previous_url"])
            if next_url.split("#", 1)[0] not in seen:
                pending.append(next_url)
        if pending and args.delay:
            time.sleep(args.delay)

    index_data = {
        "out": str(out),
        "articles": summaries,
        "failed": failures,
        "follow_previous": args.follow_previous,
        "max_articles": args.max_articles,
    }
    (out / "index.json").write_text(json.dumps(index_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # Keep stdout ASCII-safe; titles and article bodies live in the UTF-8 files.
    print(json.dumps({"out": str(out), "failed": failures, "articles": [
        {"index": item["index"], "content_chars": item["content_chars"], "image_count": item["image_count"], "error": item["error"]}
        for item in summaries
    ]}, ensure_ascii=True, indent=2))
    print(f"index: {out / 'index.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
