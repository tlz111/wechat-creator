#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build DOCX, self-contained HTML, Markdown, and a ZIP from a JSON manuscript.

Usage:
    python build_article.py --content content.json
    python build_article.py --content content.json --out output --name my-post

The JSON schema is documented in assets/SKILL.md and templates/content.example.json.
"""

from __future__ import annotations

import argparse
import base64
import html as _html
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

try:
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
except Exception as error:  # pragma: no cover
    print("build_article.py requires python-docx.", file=sys.stderr)
    print(f"Import error: {error}", file=sys.stderr)
    raise SystemExit(2)

FONT = "Microsoft YaHei"
ORANGE = RGBColor(0xE8, 0x6A, 0x17)
BODY = RGBColor(0x1F, 0x29, 0x37)
GRAY = RGBColor(0x6B, 0x72, 0x80)
DARK = RGBColor(0x11, 0x18, 0x27)
BOX_FILL = "FFF6E9"


def sanitize_name(value: str) -> str:
    value = re.sub(r'[\\/:*?"<>|]+', "_", value.strip())
    return value or "wechat-creator-output"


def set_run_font(run, size=None, bold=None, color=None):
    run.font.name = FONT
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def add_runs(p, text, size=11, color=BODY, bold=False):
    for part in re.split(r"(\*\*.*?\*\*)", text or ""):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = p.add_run(part[2:-2])
            set_run_font(r, size=size, bold=True, color=color)
        else:
            r = p.add_run(part)
            set_run_font(r, size=size, bold=bold, color=color)


def add_body(doc, text, size=11):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.75
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    add_runs(p, text, size=size, color=BODY)


def add_bullet(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.55)
    pf.first_line_indent = Cm(-0.4)
    pf.line_spacing = 1.65
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    add_runs(p, "• " + text, size=11, color=BODY)


def add_h2(doc, number, title):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(22)
    pf.space_after = Pt(10)
    pf.keep_with_next = True
    r1 = p.add_run(str(number) + "  ")
    set_run_font(r1, size=20, bold=True, color=ORANGE)
    r2 = p.add_run("｜ ")
    set_run_font(r2, size=16, bold=True, color=RGBColor(0xF0, 0xA0, 0x4B))
    r3 = p.add_run(str(title))
    set_run_font(r3, size=17, bold=True, color=DARK)


def add_docx_image(doc, path: Path, width_cm: float, caption: str = ""):
    doc.add_picture(str(path), width=Cm(width_cm))
    p = doc.paragraphs[-1]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    if caption:
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.line_spacing = 1.35
        cp.paragraph_format.space_before = Pt(0)
        cp.paragraph_format.space_after = Pt(16)
        add_runs(cp, caption, size=8.5, color=GRAY)


def set_cell_borders(cell, accent="E86A17"):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:tcBorders")):
        tcPr.remove(old)
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        if edge == "left":
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "24")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), accent)
        else:
            el.set(qn("w:val"), "nil")
        borders.append(el)
    tcPr.append(borders)


def set_cell_shading(cell, fill=BOX_FILL):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")):
        tcPr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def set_cell_margins(cell, top=150, left=240, bottom=150, right=240):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:tcMar")):
        tcPr.remove(old)
    mar = OxmlElement("w:tcMar")
    for edge, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcPr.append(mar)


def add_box(doc, title, lines):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Cm(16.4)
    cell = table.cell(0, 0)
    cell.width = Cm(16.4)
    set_cell_borders(cell)
    set_cell_shading(cell)
    set_cell_margins(cell)
    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_after = Pt(4)
    p0.paragraph_format.line_spacing = 1.4
    r = p0.add_run(title)
    set_run_font(r, size=10.5, bold=True, color=ORANGE)
    for line in lines:
        p = cell.add_paragraph()
        p.paragraph_format.line_spacing = 1.55
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        add_runs(p, line, size=10.5, color=BODY)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(2)
    sp.paragraph_format.line_spacing = 1
    sp.add_run("").font.size = Pt(2)


def add_dialogue(doc, turns):
    """Render a short transcript as a quiet, lightly filled card."""
    turns = [turn for turn in turns if isinstance(turn, dict) and str(turn.get("text", "")).strip()]
    if not turns:
        return
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Cm(16.4)
    cell = table.cell(0, 0)
    cell.width = Cm(16.4)
    set_cell_borders(cell, accent="CBD5E1")
    set_cell_shading(cell, fill="F8FAFC")
    set_cell_margins(cell)
    for index, turn in enumerate(turns):
        p = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
        p.paragraph_format.line_spacing = 1.55
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        who = str(turn.get("who", "")).strip()
        if who:
            label = p.add_run(f"{who}：")
            set_run_font(
                label,
                size=10.5,
                bold=True,
                color=GRAY if who.lower() == "ai" else ORANGE,
            )
        add_runs(p, str(turn.get("text", "")), size=10.5, color=BODY)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(2)
    sp.paragraph_format.line_spacing = 1
    sp.add_run("").font.size = Pt(2)


def add_keyline(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.2)
    pf.space_before = Pt(10)
    pf.space_after = Pt(12)
    pf.line_spacing = 1.5
    r0 = p.add_run("▌ ")
    set_run_font(r0, size=16, bold=True, color=ORANGE)
    r = p.add_run(text)
    set_run_font(r, size=14, bold=True, color=RGBColor(0x9A, 0x4A, 0x0C))


def add_note(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(12)
    pf.space_after = Pt(10)
    add_runs(p, text, size=9, color=GRAY)


def add_footer(section, footer_text: str):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(footer_text + "　｜　")
    set_run_font(r, size=8.5, color=GRAY)
    r2 = p.add_run()
    set_run_font(r2, size=8.5, color=GRAY)
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    r2._r.append(fld1)
    r2._r.append(instr)
    r2._r.append(fld2)


def block_plain_text(block: dict) -> str:
    kind = block.get("type")
    if kind in ("p", "keyline", "note"):
        return str(block.get("text", ""))
    if kind == "h2":
        return f"{block.get('number', '')} {block.get('title', '')}"
    if kind == "bullets":
        return "\n".join(str(item) for item in block.get("items", []))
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


def count_chars(text: str) -> dict:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    return {
        "cn": len(re.findall(r"[\u4e00-\u9fff]", text)),
        "chars": len(re.sub(r"\s", "", text)),
    }


def build_docx(data: dict, blocks: list[dict], out_path: Path, content_dir: Path, asset_map: dict) -> None:
    meta = data.get("meta", {})
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.1)
    section.right_margin = Cm(2.1)
    add_footer(section, str(meta.get("footer", "kgty 的公开日记")))

    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(11)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    doc.core_properties.title = str(meta.get("doc_title") or meta.get("title") or "wechat-creator")
    doc.core_properties.author = str(meta.get("author", "kgty"))
    doc.core_properties.subject = str(meta.get("subject", "wechat-creator"))

    if meta.get("kicker"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(str(meta["kicker"]))
        set_run_font(r, size=10, bold=True, color=ORANGE)
    if meta.get("title"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.3
        r = p.add_run(str(meta["title"]))
        set_run_font(r, size=22, bold=True, color=DARK)
    if meta.get("subtitle"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.55
        add_runs(p, str(meta["subtitle"]), size=11.5, color=GRAY)
    if meta.get("byline"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(str(meta["byline"]))
        set_run_font(r, size=9, color=GRAY)

    for block in blocks:
        kind = block.get("type")
        if kind == "p":
            add_body(doc, str(block.get("text", "")))
        elif kind == "bullets":
            for item in block.get("items", []):
                add_bullet(doc, str(item))
        elif kind == "h2":
            add_h2(doc, block.get("number", ""), block.get("title", ""))
        elif kind == "box":
            add_box(doc, str(block.get("title", "")), [str(x) for x in block.get("lines", [])])
        elif kind == "dialogue":
            add_dialogue(doc, block.get("turns", []))
        elif kind == "keyline":
            add_keyline(doc, str(block.get("text", "")))
        elif kind == "note":
            add_note(doc, str(block.get("text", "")))
        elif kind == "image":
            rel = asset_map.get(str(block.get("path", "")))
            if rel is None:
                raise ValueError(f"image not imported: {block.get('path')}")
            image_path = content_dir / "assets" / rel
            add_docx_image(doc, image_path, float(block.get("width_cm", 15.0)), str(block.get("caption", "")))
        else:
            raise ValueError(f"unsupported block type: {kind}")

    appendix = meta.get("appendix") or []
    if isinstance(appendix, str):
        appendix = appendix.splitlines()
    appendix = [str(x) for x in appendix if str(x).strip()]
    if appendix:
        p = doc.add_paragraph()
        p.paragraph_format.page_break_before = True
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(10)
        r = p.add_run(str(meta.get("appendix_title", "发布备注（发布前请删除）")))
        set_run_font(r, size=15, bold=True, color=DARK)
        for line in appendix:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.5
            add_runs(p, line, size=9.5, color=GRAY)

    doc.save(out_path)


def inline_html(text: str) -> str:
    escaped = _html.escape(text or "")
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)


def data_uri(path: Path) -> str:
    suffix = path.suffix.lower()
    mime = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def build_html(data: dict, blocks: list[dict], out_path: Path, content_dir: Path, asset_map: dict) -> None:
    meta = data.get("meta", {})
    parts: list[str] = []
    for block in blocks:
        kind = block.get("type")
        if kind == "p":
            parts.append(f"<p>{inline_html(str(block.get('text', '')))}</p>")
        elif kind == "bullets":
            items = "".join(f"<li>{inline_html(str(x))}</li>" for x in block.get("items", []))
            parts.append(f"<ul>{items}</ul>")
        elif kind == "h2":
            parts.append(
                f'<h2><span class="num">{_html.escape(str(block.get("number", "")))}</span>'
                f'{_html.escape(str(block.get("title", "")))}</h2>'
            )
        elif kind == "box":
            inner = "".join(f"<p>{inline_html(str(x))}</p>" for x in block.get("lines", []))
            parts.append(
                f'<div class="box"><div class="box-title">{_html.escape(str(block.get("title", "")))}</div>{inner}</div>'
            )
        elif kind == "dialogue":
            inner = "".join(
                f'<p><span class="who{" ai" if str(turn.get("who", "")).lower() == "ai" else ""}">'
                f'{_html.escape(str(turn.get("who", "")))}：</span>'
                f'{inline_html(str(turn.get("text", "")))}</p>'
                for turn in block.get("turns", [])
                if isinstance(turn, dict)
            )
            parts.append(f'<div class="dialogue">{inner}</div>')
        elif kind == "keyline":
            parts.append(f'<p class="keyline"><span class="bar">▌</span>{_html.escape(str(block.get("text", "")))}</p>')
        elif kind == "note":
            parts.append(f'<p class="note">{_html.escape(str(block.get("text", "")))}</p>')
        elif kind == "image":
            rel = asset_map.get(str(block.get("path", "")))
            if rel is None:
                raise ValueError(f"image not imported: {block.get('path')}")
            image_path = content_dir / "assets" / rel
            caption = str(block.get("caption", ""))
            cap = f"<figcaption>{_html.escape(caption)}</figcaption>" if caption else ""
            alt = _html.escape(caption or block.get("alt") or "配图")
            parts.append(f'<figure><img src="{data_uri(image_path)}" alt="{alt}">{cap}</figure>')
        else:
            raise ValueError(f"unsupported block type: {kind}")

    title = str(meta.get("html_title") or meta.get("doc_title") or meta.get("title") or "wechat-creator")
    head = []
    if meta.get("kicker"):
        head.append(f'<div class="kicker">{_html.escape(str(meta["kicker"]))}</div>')
    if meta.get("title"):
        head.append(f'<h1>{_html.escape(str(meta["title"]))}</h1>')
    if meta.get("subtitle"):
        head.append(f'<p class="subtitle">{_html.escape(str(meta["subtitle"]))}</p>')
    if meta.get("byline"):
        head.append(f'<p class="byline">{_html.escape(str(meta["byline"]))}</p>')

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{_html.escape(title)}</title>
<style>
  :root {{ --orange:#e86a17; --ink:#1f2937; --muted:#6b7280; --bg:#f4f5f7; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
    line-height:1.95; font-size:17px; }}
  article {{ max-width:760px; margin:28px auto; background:#fff; padding:42px 52px 60px;
    box-shadow:0 4px 30px rgba(15,23,42,.08); border-radius:6px; }}
  .kicker {{ color:var(--orange); font-weight:700; letter-spacing:1px; font-size:14px; margin-bottom:8px; }}
  h1 {{ font-size:32px; line-height:1.45; margin:0 0 14px; letter-spacing:.5px; color:#111827; }}
  .subtitle {{ color:#4b5563; font-size:16px; line-height:1.75; margin:0 0 10px; }}
  .byline {{ color:#9ca3af; font-size:13px; margin:0 0 22px; }}
  figure {{ margin:26px 0; }}
  figure img {{ width:100%; display:block; border-radius:8px; }}
  figcaption {{ color:#9ca3af; font-size:12.5px; line-height:1.6; text-align:center; margin-top:8px; }}
  p {{ margin:0 0 18px; }}
  h2 {{ font-size:24px; line-height:1.45; margin:46px 0 18px; padding-bottom:10px;
    border-bottom:1px solid #f0e1cf; display:flex; align-items:baseline; gap:10px; }}
  h2 .num {{ color:var(--orange); font-size:30px; font-weight:800; letter-spacing:0; }}
  ul {{ margin:0 0 18px; padding-left:1.4em; }}
  li {{ margin:0 0 6px; }}
  strong {{ color:#111827; }}
  .box {{ background:#fff6e9; border-left:4px solid #f0b15c; padding:18px 24px 14px;
    border-radius:8px; margin:24px 0; }}
  .box-title {{ color:var(--orange); font-weight:700; font-size:15.5px; margin-bottom:6px; }}
  .box p {{ margin:0 0 8px; font-size:15.5px; }}
  .dialogue {{ background:#f8fafc; border-left:4px solid #cbd5e1; padding:18px 24px 14px;
    border-radius:8px; margin:24px 0; }}
  .dialogue p {{ margin:0 0 8px; font-size:15.5px; }}
  .dialogue .who {{ color:var(--orange); font-weight:700; }}
  .dialogue .who.ai {{ color:var(--muted); }}
  .keyline {{ font-size:21px; font-weight:800; color:#9a4a0c; line-height:1.65;
    margin:26px 0; padding-left:4px; }}
  .keyline .bar {{ color:var(--orange); margin-right:6px; }}
  .note {{ color:#9ca3af; font-size:13px; line-height:1.8; border-top:1px solid #eef0f3;
    padding-top:16px; margin-top:26px; }}
  @media (max-width:640px) {{
    article {{ margin:0; padding:26px 20px 40px; border-radius:0; }}
    h1 {{ font-size:25px; }}
    h2 {{ font-size:20px; }}
    h2 .num {{ font-size:24px; }}
    .keyline {{ font-size:18px; }}
    body {{ font-size:16px; }}
  }}
</style>
</head>
<body>
<article>
{"".join(head)}
{"".join(parts)}
</article>
</body>
</html>"""
    out_path.write_text(html_doc, encoding="utf-8")


def build_md(data: dict, blocks: list[dict], out_path: Path, content_dir: Path, asset_map: dict) -> None:
    meta = data.get("meta", {})
    lines: list[str] = []
    if meta.get("kicker"):
        lines += [f"*{meta['kicker']}*", ""]
    if meta.get("title"):
        lines += [f"# {meta['title']}", ""]
    if meta.get("subtitle"):
        lines += [f"> {meta['subtitle']}", ""]
    if meta.get("byline"):
        lines += [str(meta["byline"]), ""]
    for block in blocks:
        kind = block.get("type")
        if kind == "p":
            lines += [str(block.get("text", "")), ""]
        elif kind == "bullets":
            lines += [f"- {str(item)}" for item in block.get("items", [])]
            lines += [""]
        elif kind == "h2":
            lines += [f"## {block.get('number', '')}｜{block.get('title', '')}", ""]
        elif kind == "box":
            lines += [f"> **{block.get('title', '')}**", ">"]
            lines += [f"> {str(line)}" for line in block.get("lines", [])]
            lines += [""]
        elif kind == "dialogue":
            for turn in block.get("turns", []):
                if isinstance(turn, dict):
                    lines += [f"**{turn.get('who', '')}：** {turn.get('text', '')}", ""]
        elif kind == "keyline":
            lines += [f"> **{block.get('text', '')}**", ""]
        elif kind == "note":
            lines += [f"<small>{block.get('text', '')}</small>", ""]
        elif kind == "image":
            rel = asset_map.get(str(block.get("path", "")))
            if rel is None:
                raise ValueError(f"image not imported: {block.get('path')}")
            alt = str(block.get("caption", "")).split("｜")[0] or block.get("alt") or "配图"
            lines += [f"![{alt}](assets/{rel})", ""]
            if block.get("caption"):
                lines += [f"*{block['caption']}*", ""]
        else:
            raise ValueError(f"unsupported block type: {kind}")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build WeChat article outputs from a JSON manuscript.")
    parser.add_argument("--content", required=True, help="Path to content JSON")
    parser.add_argument("--out", help="Output directory (default: content file directory)")
    parser.add_argument("--name", help="Output base name (overrides meta.output_name)")
    parser.add_argument("--no-zip", action="store_true", help="Skip the delivery ZIP")
    args = parser.parse_args()

    content_path = Path(args.content).resolve()
    if not content_path.is_file():
        print(f"Content file not found: {content_path}", file=sys.stderr)
        return 2
    data = json.loads(content_path.read_text(encoding="utf-8"))
    meta = data.get("meta", {})
    blocks = data.get("blocks", [])
    if not isinstance(blocks, list):
        print("content.blocks must be a list", file=sys.stderr)
        return 2
    content_dir = content_path.parent
    out_dir = Path(args.out).resolve() if args.out else content_dir
    asset_dir = out_dir / "assets"
    asset_dir.mkdir(parents=True, exist_ok=True)

    asset_map: dict[str, str] = {}
    used_names: dict[str, Path] = {}
    for block in blocks:
        if block.get("type") != "image":
            continue
        raw_path = str(block.get("path", ""))
        if not raw_path:
            raise ValueError("image block is missing path")
        source = (content_dir / raw_path).resolve() if not Path(raw_path).is_absolute() else Path(raw_path).resolve()
        if not source.is_file():
            print(f"Image not found: {source}", file=sys.stderr)
            return 2
        key = str(source)
        if key in asset_map:
            block["path"] = key
            continue
        base_name = source.name
        name = base_name
        stem, suffix = source.stem, source.suffix
        counter = 2
        while name in used_names and used_names[name] != source:
            name = f"{stem}-{counter}{suffix}"
            counter += 1
        used_names[name] = source
        target = asset_dir / name
        if not target.exists() or target.resolve() != source:
            shutil.copyfile(source, target)
        asset_map[key] = name
        block["path"] = key

    name = sanitize_name(str(args.name or meta.get("output_name") or meta.get("slug") or "wechat-creator-output"))
    docx_path = out_dir / f"{name}.docx"
    html_path = out_dir / f"{name}.html"
    md_path = out_dir / f"{name}.md"

    build_docx(data, blocks, docx_path, out_dir, asset_map)
    build_html(data, blocks, html_path, out_dir, asset_map)
    build_md(data, blocks, md_path, out_dir, asset_map)

    body_parts = [str(meta.get("kicker", "")), str(meta.get("title", "")), str(meta.get("subtitle", "")), str(meta.get("byline", ""))]
    caption_parts: list[str] = []
    for block in blocks:
        if block.get("type") == "image":
            caption_parts.append(str(block.get("caption", "")))
        else:
            body_parts.append(block_plain_text(block))
    body_text = "\n".join(body_parts)
    caption_text = "\n".join(caption_parts)
    report = {
        "name": name,
        "outputs": {"docx": str(docx_path), "html": str(html_path), "md": str(md_path)},
        "body": count_chars(body_text),
        "captions": count_chars(caption_text),
        "visible": count_chars(body_text + "\n" + caption_text),
        "image_count": len(asset_map),
    }

    if not args.no_zip:
        zip_path = out_dir / f"{name}.zip"
        readme = out_dir / "README.txt"
        notice = str(meta.get("notice", "")).strip()
        readme_lines = [
            f"{meta.get('title', name)}",
            "",
            f"kicker: {meta.get('kicker', '')}",
            f"byline: {meta.get('byline', '')}",
            f"author: {meta.get('author', 'kgty')}",
            "",
            "Files:",
            f"- {docx_path.name}",
            f"- {html_path.name}",
            f"- {md_path.name}",
            "- assets/ (images referenced by the article)",
            "- content.json (manuscript source)",
        ]
        if notice:
            readme_lines += ["", notice]
        readme.write_text("\n".join(readme_lines), encoding="utf-8")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for file in (docx_path, html_path, md_path, readme, content_path):
                arcname = "content.json" if file == content_path else file.name
                archive.write(file, arcname)
            for rel in sorted(set(asset_map.values())):
                archive.write(asset_dir / rel, f"assets/{rel}")
        report["outputs"]["zip"] = str(zip_path)
        readme.unlink(missing_ok=True)

    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
