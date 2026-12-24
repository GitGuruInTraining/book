#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract EPUB to cleaned markdown chapters and optionally initialize Obsidian vault stubs."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


SKIP_TITLES = {
    "扉页", "版权页", "目录", "目 录", "书名页", "版权信息", "版权申明", "版权声明",
    "文前", "内容提要", "封面", "cover", "toc", "copyright", "title page",
}


def find_pandoc() -> str:
    candidates = [
        shutil.which("pandoc"),
        r"C:\Program Files\Pandoc\pandoc.exe",
        r"C:\Program Files (x86)\Pandoc\pandoc.exe",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    raise SystemExit("Error: pandoc not found on PATH or standard Windows install paths.")


def safe_filename(name: str) -> str:
    name = name.replace(":", "：").replace("?", "？").replace("/", "／")
    name = re.sub(r'[\\*<>"|]', "", name)
    return re.sub(r"\s+", " ", name).strip()[:80] or "未命名章节"


def clean_markup(text: str) -> str:
    text = re.sub(r"\[\]\{#[^}]+\}", "", text)
    text = re.sub(r"\{#[^}]+\}", "", text)
    text = re.sub(r"\{\.[^}]+\}", "", text)
    text = re.sub(r"`<[^`]+>`\{=html\}", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def yq(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def parse_epub_metadata(epub_path: Path) -> dict:
    title = epub_path.stem
    author = "Unknown"
    try:
        with zipfile.ZipFile(epub_path) as zf:
            opf_name = next((n for n in zf.namelist() if n.endswith(".opf")), None)
            if opf_name:
                root = ET.fromstring(zf.read(opf_name))
                for elem in root.iter():
                    tag = elem.tag.split("}")[-1].lower()
                    if tag == "title" and elem.text and title == epub_path.stem:
                        title = elem.text.strip()
                    elif tag == "creator" and elem.text and author == "Unknown":
                        author = elem.text.strip()
    except Exception:
        pass
    return {"title": title, "author": author}


def split_markdown_chapters(markdown_text: str) -> list[tuple[str, str]]:
    for level in (1, 2):
        prefix = "#" * level + " "
        pattern = re.compile(rf"^({re.escape(prefix)}.+)$", re.MULTILINE)
        parts = pattern.split(markdown_text)
        if len(parts) >= 5:
            chapters = []
            i = 1
            while i < len(parts):
                heading = parts[i].strip()
                raw_title = re.sub(r"^#{1,6}\s+", "", heading).strip()
                raw_title = re.sub(r"\[\]\{#[^}]+\}", "", raw_title).strip()
                body = parts[i + 1] if i + 1 < len(parts) else ""
                if raw_title and raw_title.lower() not in SKIP_TITLES:
                    chapters.append((raw_title, body))
                i += 2
            if len(chapters) >= 2:
                return chapters
    return [("Full Text", markdown_text)]


def build_chapter_stub(book: str, num: str, title: str, prev_name: str, next_name: str, mode: str = "standard") -> str:
    heading = f"{num} {title}"
    ch_val = int(num) if num.isdigit() else yq(num)
    mode_line = f"mode: {mode}\n" if mode in ("文学", "历史") else ""
    return f"""---
title: {yq(heading)}
type: 章节
{mode_line}book: {yq(book)}
chapter: {ch_val}
status: 待读
prev: {yq(f"[[{prev_name}]]")}
next: {yq(f"[[{next_name}]]")}
aliases:
  - {yq(title)}
  - {yq(heading)}
tags:
  - 章节
  - {book}
---

# {heading}

上一篇：[[{prev_name}]] · 下一篇：[[{next_name}]]
"""


CATEGORY_FOLDERS = {
    "思维与方法": "01 思维与方法",
    "哲学与思想": "02 哲学与思想",
    "社会与田野": "03 社会与田野",
    "政治与法治": "04 政治与法治",
    "经济与商业": "05 经济与商业",
    "历史与演进": "06 历史与演进",
    "文学与艺术": "07 文学与艺术",
    "心理与行为": "08 心理与行为",
    "数理与科学": "09 数理与科学",
}


def resolve_category(raw: str) -> tuple[str, str]:
    """Return (clean_yaml_category, physical_folder_name)."""
    s = raw.strip()
    if not s:
        return "", ""
    if s in CATEGORY_FOLDERS:
        return s, CATEGORY_FOLDERS[s]
    for clean, folder in CATEGORY_FOLDERS.items():
        if s == folder:
            return clean, folder
    return s, s


def build_moc(book: str, author: str, index: list[dict], category: str = "", mode: str = "standard") -> str:
    rows = "\n".join(
        f"| {item['id']} | （待填写） | [[{Path(item['file']).stem}]] |"
        for item in index
    )
    mode_line = f"mode: {mode}\n" if mode in ("文学", "历史") else ""
    return f"""---
title: {yq(book)}
type: moc
{mode_line}category: {yq(category) if category else '""'}
domains: []
book: {yq(book)}
author: {yq(author)}
status: 待读
aliases:
  - {yq(author)}
tags:
  - moc
  - {book}
---

# {book}

（一句话点出全书主线、核心盯法与边界。）

## 章节

| 章 | 这一章在干什么 | 笔记 |
|----|----------------|------|
{rows}

## 概念

（写完各章后汇总本书核心概念卡。）
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract EPUB into clean chapter markdown splits.")
    parser.add_argument("epub", type=Path, help="Path to input .epub file")
    parser.add_argument("work_dir", type=Path, help="Working directory for full_text.md and chapters_split/")
    parser.add_argument("--book", type=str, default=None, help="Book title used in Obsidian stubs")
    parser.add_argument("--vault-root", type=Path, default=None, help="Obsidian vault root directory")
    parser.add_argument("--stubs", action="store_true", help="Create MOC and chapter stub files in vault")
    parser.add_argument("--category", type=str, default="", help="Canonical MOC category label")
    parser.add_argument("--mode", type=str, default="standard", choices=["standard", "历史", "文学"], help="Note structure mode")
    args = parser.parse_args()

    if not args.epub.is_file():
        raise SystemExit(f"Error: EPUB not found: {args.epub}")

    pandoc = find_pandoc()
    meta = parse_epub_metadata(args.epub)
    book_title = args.book or safe_filename(meta["title"])

    args.work_dir.mkdir(parents=True, exist_ok=True)
    full_md = args.work_dir / "full_text.md"
    res = subprocess.run(
        [pandoc, str(args.epub), "-t", "markdown", "--wrap=none", "-o", str(full_md)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        raise SystemExit(f"pandoc failed:\n{res.stderr}")

    raw_text = full_md.read_text(encoding="utf-8")
    chapters = split_markdown_chapters(raw_text)

    split_dir = args.work_dir / "chapters_split"
    if split_dir.exists():
        shutil.rmtree(split_dir)
    split_dir.mkdir(parents=True, exist_ok=True)

    width = max(2, len(str(len(chapters))))
    index = []
    for idx, (title, body) in enumerate(chapters, start=1):
        num = f"{idx:0{width}d}"
        fname = f"{num} {safe_filename(title)}.md"
        (split_dir / fname).write_text(f"# {title}\n\n{clean_markup(body)}", encoding="utf-8")
        index.append({"id": num, "title": title, "file": fname, "chars": len(body)})

    (args.work_dir / "split_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    meta_out = {**meta, "book": book_title, "total_chapters": len(index), "chapters": index}
    (args.work_dir / "metadata.json").write_text(
        json.dumps(meta_out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Extracted {len(index)} chapter(s) to {split_dir}")

    if args.stubs:
        if not args.vault_root:
            raise SystemExit("Error: --vault-root is required when --stubs is enabled.")
        clean_cat, cat_folder = resolve_category(args.category)
        book_dir = (args.vault_root / cat_folder / book_title) if cat_folder else (args.vault_root / book_title)
        ch_dir = book_dir / "章节"
        concept_dir = book_dir / "概念"
        ch_dir.mkdir(parents=True, exist_ok=True)
        concept_dir.mkdir(parents=True, exist_ok=True)

        stems = [Path(item["file"]).stem for item in index]
        for i, item in enumerate(index):
            prev_name = book_title if i == 0 else stems[i - 1]
            next_name = book_title if i == len(index) - 1 else stems[i + 1]
            target = ch_dir / item["file"]
            if not target.exists():
                target.write_text(
                    build_chapter_stub(book_title, item["id"], item["title"], prev_name, next_name, args.mode),
                    encoding="utf-8",
                )
        moc_path = book_dir / f"{book_title}.md"
        if not moc_path.exists():
            moc_path.write_text(build_moc(book_title, meta["author"], index, clean_cat, args.mode), encoding="utf-8")
        print(f"Initialized Obsidian stubs under {book_dir}")


if __name__ == "__main__":
    main()
