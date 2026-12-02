#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-shot: clean stubs, rename splits, re-split Myers by real chapters."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

VAULT = Path(r"D:\workspace\book")


def yq(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def build_stub(book: str, num: str, title: str, prev_name: str, next_name: str) -> str:
    heading = f"{num} {title}"
    ch_val = int(num) if num.isdigit() else yq(num)
    return f"""---
title: {yq(heading)}
type: 章节
book: {yq(book)}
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


def build_moc(book: str, author: str, index: list[dict]) -> str:
    rows = "\n".join(
        f"| {item['id']} | （待填写） | [[{Path(item['file']).stem}]] |"
        for item in index
    )
    return f"""---
title: {yq(book)}
type: moc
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


def clean_markup(text: str) -> str:
    text = re.sub(r"\[\]\{#[^}]+\}", "", text)
    text = re.sub(r"\{#[^}]+\}", "", text)
    text = re.sub(r"\{\.[^}]+\}", "", text)
    text = re.sub(r"`<[^`]+>`\{=html\}", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def first_in(dir_path: Path, prefix: str) -> Path:
    hits = sorted(dir_path.glob(prefix + "*"))
    if not hits:
        raise SystemExit(f"missing {prefix}* in {dir_path}")
    return hits[0]


def write_split(path: Path, title: str, body: str) -> int:
    path.write_text(f"# {title}\n\n{clean_markup(body)}", encoding="utf-8")
    return len(body)


def rebuild(book: str, author: str, work_dir: Path, chapters: list[tuple[str, str, str]]) -> None:
    """chapters: (id, title, body). Rebuild split dir + vault stubs."""
    split_dir = work_dir / "chapters_split"
    if split_dir.exists():
        shutil.rmtree(split_dir)
    split_dir.mkdir(parents=True)

    book_dir = VAULT / book
    ch_dir = book_dir / "章节"
    if ch_dir.exists():
        shutil.rmtree(ch_dir)
    ch_dir.mkdir(parents=True)
    (book_dir / "概念").mkdir(parents=True, exist_ok=True)

    index = []
    for num, title, body in chapters:
        fname = f"{num} {title}.md"
        chars = write_split(split_dir / fname, title, body)
        index.append({"id": num, "title": title, "file": fname, "chars": chars})

    stems = [Path(item["file"]).stem for item in index]
    for i, item in enumerate(index):
        prev_name = book if i == 0 else stems[i - 1]
        next_name = book if i == len(index) - 1 else stems[i + 1]
        (ch_dir / item["file"]).write_text(
            build_stub(book, item["id"], item["title"], prev_name, next_name),
            encoding="utf-8",
        )

    moc_path = book_dir / f"{book}.md"
    moc_path.write_text(build_moc(book, author, index), encoding="utf-8")
    (work_dir / "split_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"{book}: {len(index)} chapters -> {book_dir}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def strip_heading(text: str) -> str:
    return re.sub(r"^# .+\n+", "", text, count=1)


def mill() -> None:
    src = VAULT / ".book-work-论自由" / "chapters_split"
    mapping = [
        ("00", "导读", first_in(src, "02 ")),
        ("01", "引论", first_in(src, "04 ")),
        ("02", "论思想言论自由", first_in(src, "05 ")),
        ("03", "论作为幸福因素之一的个性自由", first_in(src, "06 ")),
        ("04", "论社会权力之于个人的限度", first_in(src, "07 ")),
        ("05", "论自由原则的应用", first_in(src, "08 ")),
    ]
    chapters = [(n, t, strip_heading(read(p))) for n, t, p in mapping]
    rebuild("论自由", "约翰·穆勒", VAULT / ".book-work-论自由", chapters)


def lewis() -> None:
    src = VAULT / ".book-work-批评官员的尺度" / "chapters_split"
    mapping = [
        ("00", "批评的限度就是民主的尺度", "03 批评的限度就是民主的尺度.md"),
        ("01", "关注他们的呐喊", "05 第一章 关注他们的呐喊.md"),
        ("02", "蒙哥马利的反击", "06 第二章 蒙哥马利的反击.md"),
        ("03", "南方的忧伤", "07 第三章 南方的忧伤.md"),
        ("04", "初审失利", "08 第四章 初审失利.md"),
        ("05", "媒体噤声", "09 第五章 媒体噤声.md"),
        ("06", "自由的含义", "10 第六章 自由的含义.md"),
        ("07", "言者有罪", "11 第七章 言者有罪.md"),
        ("08", "人生就是一场实验", "12 第八章 人生就是一场实验.md"),
        ("09", "伟大的异议者", "13 第九章 伟大的异议者.md"),
        ("10", "三天过去了，共和国安然无恙", "14 第十章 三天过去了，共和国安然无恙！.md"),
        ("11", "向最高法院进军", "15 第十一章 向最高法院进军.md"),
        ("12", "永远都不是时候", "16 第十二章 永远都不是时候.md"),
        ("13", "最高司法殿堂上的交锋", "17 第十三章 最高司法殿堂上的交锋.md"),
        ("14", "批评官员的自由", "18 第十四章 批评官员的自由.md"),
        ("15", "这是值得当街起舞的时刻", "19 第十五章 这是值得当街起舞的时刻.md"),
        ("16", "判决背后的纷争", "20 第十六章 判决背后的纷争.md"),
        ("17", "连锁反应", "21 第十七章 连锁反应.md"),
        ("18", "舞已结束", "22 第十八章 舞已结束.md"),
        ("19", "重绘蓝图", "23 第十九章 重绘蓝图？.md"),
        ("20", "乐观主义者", "24 第二十章 乐观主义者.md"),
    ]
    chapters = [(n, t, strip_heading(read(src / f))) for n, t, f in mapping]
    rebuild("批评官员的尺度", "安东尼·刘易斯", VAULT / ".book-work-批评官员的尺度", chapters)


def anthro() -> None:
    src = VAULT / ".book-work-人类学的邀请" / "chapters_split"
    mapping = [
        ("00", "第4版前言", first_in(src, "02 ")),
        ("01", "进化与种族批判", first_in(src, "05 ")),
        ("02", "人类学和文化", first_in(src, "06 ")),
        ("03", "民族志", first_in(src, "07 ")),
        ("04", "历史、变迁和适应", first_in(src, "09 ")),
        ("05", "性别、权力和不平等", first_in(src, "10 ")),
        ("06", "工作、成功和孩子", first_in(src, "11 ")),
        ("07", "知识、信仰和怀疑", first_in(src, "12 ")),
        ("08", "结语", first_in(src, "13 ")),
    ]
    chapters = [(n, t, strip_heading(read(p))) for n, t, p in mapping]
    rebuild("人类学的邀请", "卢克·拉斯特", VAULT / ".book-work-人类学的邀请", chapters)


def intimate() -> None:
    src = VAULT / ".book-work-亲密关系" / "chapters_split"
    mapping = [
        ("00", "前言", first_in(src, "06 ")),
        ("01", "人际关系的构成", first_in(src, "07 ")),
        ("02", "研究方法", first_in(src, "08 ")),
        ("03", "吸引力", first_in(src, "09 ")),
        ("04", "社会认知", first_in(src, "10 ")),
        ("05", "沟通", first_in(src, "11 ")),
        ("06", "相互依赖", first_in(src, "12 ")),
        ("07", "友谊", first_in(src, "13 ")),
        ("08", "爱情", first_in(src, "14 ")),
        ("09", "性爱", first_in(src, "15 ")),
        ("10", "压力与紧张", first_in(src, "16 ")),
        ("11", "冲突", first_in(src, "17 ")),
        ("12", "权力和暴力", first_in(src, "18 ")),
        ("13", "亲密关系的解体与消亡", first_in(src, "19 ")),
        ("14", "亲密关系的维持和修复", first_in(src, "20 ")),
    ]
    chapters = [(n, t, strip_heading(read(p))) for n, t, p in mapping]
    rebuild("亲密关系", "罗兰·米勒", VAULT / ".book-work-亲密关系", chapters)


def math_book() -> None:
    src = VAULT / ".book-work-什么是数学" / "chapters_split"
    ch3 = "\n\n".join(
        strip_heading(read(p))
        for p in [
            first_in(src, "13 "),
            first_in(src, "14 "),
            first_in(src, "15 "),
        ]
    )
    mapping = [
        ("00", "什么是数学", first_in(src, "08 ")),
        ("01", "自然数", first_in(src, "09 ")),
        ("02", "数论", first_in(src, "10 ")),
        ("03", "数学中的数系", first_in(src, "11 ")),
        ("04", "集合代数", first_in(src, "12 ")),
        ("06", "射影几何", first_in(src, "16 ")),
        ("07", "拓扑学", first_in(src, "17 ")),
        ("08", "函数和极限", first_in(src, "18 ")),
        ("09", "极大与极小", first_in(src, "20 ")),
        ("10", "微积分", first_in(src, "21 ")),
        ("11", "最新进展", first_in(src, "23 ")),
    ]
    chapters = [(n, t, strip_heading(read(p))) for n, t, p in mapping]
    chapters.insert(5, ("05", "几何作图", ch3))
    rebuild("什么是数学", "R·柯朗", VAULT / ".book-work-什么是数学", chapters)


def aronson() -> None:
    src = VAULT / ".book-work-社会心理学-阿伦森" / "chapters_split"
    mapping = [
        ("00", "前言", first_in(src, "06 ")),
        ("01", "社会心理学导论", first_in(src, "08 ")),
        ("02", "方法论", first_in(src, "09 ")),
        ("03", "社会认知", first_in(src, "10 ")),
        ("04", "社会知觉", first_in(src, "11 ")),
        ("05", "自我", first_in(src, "12 ")),
        ("06", "认知失调与保护自尊的需要", first_in(src, "13 ")),
        ("07", "态度与态度的改变", first_in(src, "14 ")),
        ("08", "从众与服从", first_in(src, "15 ")),
        ("09", "团体过程", first_in(src, "16 ")),
        ("10", "人际吸引", first_in(src, "17 ")),
        ("11", "亲社会行为", first_in(src, "18 ")),
        ("12", "侵犯", first_in(src, "19 ")),
        ("13", "偏见", first_in(src, "20 ")),
        ("14", "可持续的幸福的未来", first_in(src, "21 ")),
        ("15", "社会心理学与健康", first_in(src, "22 ")),
        ("16", "社会心理学与法律", first_in(src, "23 ")),
    ]
    chapters = [(n, t, strip_heading(read(p))) for n, t, p in mapping]
    rebuild("社会心理学（阿伦森）", "埃略特·阿伦森", VAULT / ".book-work-社会心理学-阿伦森", chapters)


def split_myers_chapters() -> list[tuple[str, str, str]]:
    src = VAULT / ".book-work-社会心理学" / "chapters_split"
    blobs = [
        first_in(src, "11 "),  # 致谢 + 第1章
        first_in(src, "12 "),
        first_in(src, "13 "),
        first_in(src, "14 "),
        first_in(src, "15 "),
    ]
    text = "\n\n".join(read(p) for p in blobs)
    pattern = re.compile(r"^## \[第(\d+)章\]\s*(.+)$", re.M)
    matches = list(pattern.finditer(text))
    out = []
    for i, m in enumerate(matches):
        num = int(m.group(1))
        raw_title = m.group(2)
        raw_title = re.sub(r"\[\]\{[^}]*\}", "", raw_title)
        raw_title = re.sub(r"\s+", " ", raw_title).strip(" ：:")
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end]
        out.append((f"{num:02d}", raw_title, body))
    return out


def myers() -> None:
    chapters = split_myers_chapters()
    if len(chapters) != 16:
        raise SystemExit(f"Myers expected 16 chapters, got {len(chapters)}: {[c[1] for c in chapters]}")
    rebuild("社会心理学", "戴维·迈尔斯", VAULT / ".book-work-社会心理学", chapters)


if __name__ == "__main__":
    mill()
    lewis()
    anthro()
    intimate()
    math_book()
    aronson()
    myers()
    print("done")
