# -*- coding: utf-8 -*-
"""Clean chapter splits, copy real figures, write vault stubs for 第五阶段 7 books."""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

VAULT = Path(r"D:\workspace\book")
IMG_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"}
SKIP_IMG = {"cover.jpg", "note.png", "file3.jpg"}  # covers / footnote icons


def clean_title(raw: str) -> str:
    t = re.sub(r"\s*\{[^}]*\}\s*", "", raw)
    t = re.sub(r"!\[.*?\]\([^)]*\)", "", t)
    zh = re.findall(r"\[([^\]]+)\]\{\.ch-zh\}", raw)
    if zh:
        t = zh[-1]
    t = t.replace("{.ch-zh}", "").replace("{.ch-en}", "").replace("{.ch-num}", "")
    t = re.sub(r"\[([^\]]+)\]\{\.ch-[^}]+\}", r"\1", t)
    t = re.sub(r"\[([^\]]+)\]\{\.part-[^}]+\}", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip(" .")
    t = t.replace("：", "：")
    return t


def yq(s: str) -> str:
    return json.dumps(str(s), ensure_ascii=False)


def extract_images(epub: Path, dest: Path) -> dict[str, Path]:
    dest.mkdir(parents=True, exist_ok=True)
    mapping = {}
    with zipfile.ZipFile(epub) as zf:
        for name in zf.namelist():
            p = Path(name)
            if p.suffix.lower() not in IMG_EXTS:
                continue
            low = p.name.lower()
            if low in SKIP_IMG or low.startswith("cover"):
                continue
            out = dest / p.name
            if out.exists():
                continue
            out.write_bytes(zf.read(name))
            mapping[p.name] = out
            mapping[low] = out
    return mapping


def referenced_images(text: str) -> list[str]:
    found = []
    for m in re.finditer(r"!\[.*?\]\((?:media/)?([^)]+)\)", text):
        name = Path(m.group(1)).name
        if name.lower() in SKIP_IMG or name.lower().startswith("cover"):
            continue
        if name not in found:
            found.append(name)
    return found


def write_chapter_file(dir_: Path, num: str, title: str, body: str) -> dict:
    safe = re.sub(r'[\\*<>"|]', "", title.replace(":", "：").replace("?", "？").replace("/", "／"))[:60]
    fname = f"{num} {safe}.md"
    text = f"# {title}\n\n{body.strip()}\n"
    (dir_ / fname).write_text(text, encoding="utf-8")
    return {"id": num, "title": title, "file": fname, "chars": len(body), "images": referenced_images(body)}


def stub(book: str, num: str, title: str, prev: str, nxt: str) -> str:
    heading = f"{num} {title}"
    ch_val = int(num)
    return f"""---
title: {yq(heading)}
type: 章节
book: {yq(book)}
chapter: {ch_val}
status: 待读
prev: {yq(f"[[{prev}]]")}
next: {yq(f"[[{nxt}]]")}
aliases:
  - {yq(title)}
  - {yq(heading)}
tags:
  - 章节
  - {book}
---

# {heading}

上一篇：[[{prev}]] · 下一篇：[[{nxt}]]
"""


def moc_stub(book: str, author: str, rows: list[tuple[str, str]]) -> str:
    table = "\n".join(f"| {n} | （待填写） | [[{n} {t}]] |" for n, t in rows)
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
{table}

## 概念

（写完各章后汇总本书核心概念卡。）
"""


def install_vault(book: str, author: str, items: list[dict]):
    book_dir = VAULT / book
    ch_dir = book_dir / "章节"
    (book_dir / "概念").mkdir(parents=True, exist_ok=True)
    ch_dir.mkdir(parents=True, exist_ok=True)
    stems = [Path(it["file"]).stem for it in items]
    for i, it in enumerate(items):
        prev = book if i == 0 else stems[i - 1]
        nxt = book if i == len(items) - 1 else stems[i + 1]
        target = ch_dir / it["file"]
        if not target.exists() or target.stat().st_size < 400:
            target.write_text(stub(book, it["id"], it["title"], prev, nxt), encoding="utf-8")
    moc = book_dir / f"{book}.md"
    if not moc.exists() or "待填写" in moc.read_text(encoding="utf-8"):
        moc.write_text(moc_stub(book, author, [(it["id"], it["title"]) for it in items]), encoding="utf-8")


def concat(parts: list[str]) -> str:
    return "\n\n".join(p.strip() for p in parts if p and p.strip())


def load_map(work: Path) -> dict[str, Path]:
    split = work / "chapters_split"
    files = {}
    for f in split.glob("*.md"):
        files[f.name] = f
    # also index by leading number
    by_id = {}
    for f in files.values():
        m = re.match(r"^(\d+)", f.name)
        if m:
            by_id[m.group(1)] = f
    return by_id


def read_id(work: Path, num: str) -> str:
    f = load_map(work)[num]
    return f.read_text(encoding="utf-8")


def rebuild(work: Path, items: list[dict]):
    split = work / "chapters_split"
    # keep old as _raw once
    raw = work / "chapters_raw"
    if not raw.exists():
        shutil.copytree(split, raw)
    shutil.rmtree(split)
    split.mkdir()
    index = []
    for it in items:
        rec = write_chapter_file(split, it["id"], it["title"], it["body"])
        rec["source_ids"] = it.get("source_ids", [])
        index.append(rec)
        print(f"  {rec['id']} {rec['title']}  {rec['chars']} chars  imgs={len(rec['images'])}")
    (work / "split_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return index


# ---------- books ----------

def prep_science():
    work = VAULT / ".book-work-科学究竟是什么"
    print("== 科学究竟是什么")
    bodies = {f"{i:02d}": read_id(work, f"{i:02d}") for i in range(1, 29)}
    preface = concat([bodies["03"], bodies["05"], bodies["06"], bodies["07"], bodies["08"], bodies["09"]])
    items = [{"id": "00", "title": "导言", "body": preface, "source_ids": ["03","05","06","07","08","09"]}]
    titles = [
        (1, "10", "科学是从经验事实中推导出来的知识"),
        (2, "11", "作为实践介入的观察"),
        (3, "12", "实验"),
        (4, "13", "从事实中推导出理论：归纳推理"),
        (5, "14", "介绍否证主义"),
        (6, "15", "精致否证主义、新颖的预见和科学的成长"),
        (7, "16", "否证主义的局限性"),
        (8, "17", "库恩的范式"),
        (9, "18", "研究纲领"),
        (10, "19", "费耶阿本德的无政府主义科学理论"),
        (11, "20", "方法中的方法论变革"),
        (12, "21", "贝叶斯方法"),
        (13, "22", "新实验主义"),
        (14, "23", "为什么世界应当遵循规律"),
        (15, "24", "实在论与反实在论"),
        (16, "25", "第三版结语"),
        (17, "26", "增补篇"),
    ]
    for n, sid, title in titles:
        items.append({"id": f"{n:02d}", "title": title, "body": bodies[sid], "source_ids": [sid]})
    idx = rebuild(work, items)
    install_vault("科学究竟是什么", "[英] A. F. 查尔默斯", idx)
    # few diagrams
    extract_images(VAULT / "源书籍" / "科学究竟是什么.epub", VAULT / "科学究竟是什么" / "图版")
    # drop leftover covers if any
    for p in (VAULT / "科学究竟是什么" / "图版").glob("*"):
        if p.name.lower() in SKIP_IMG:
            p.unlink()


def prep_seven():
    work = VAULT / ".book-work-七堂极简物理课"
    print("== 七堂极简物理课")
    bodies = {f"{i:02d}": read_id(work, f"{i:02d}") for i in range(1, 13)}
    items = [
        {"id": "00", "title": "自序", "body": concat([bodies["02"], bodies["03"]])},
        {"id": "01", "title": "最美的理论", "body": bodies["04"]},
        {"id": "02", "title": "量子", "body": bodies["05"]},
        {"id": "03", "title": "宇宙的构造", "body": bodies["06"]},
        {"id": "04", "title": "粒子", "body": bodies["07"]},
        {"id": "05", "title": "空间的颗粒", "body": bodies["08"]},
        {"id": "06", "title": "概率、时间和黑洞的热", "body": bodies["09"]},
        {"id": "07", "title": "我们", "body": bodies["10"]},
    ]
    idx = rebuild(work, items)
    install_vault("七堂极简物理课", "[意]卡洛·罗韦利", idx)
    extract_images(VAULT / "源书籍" / "七堂极简物理课.epub", VAULT / "七堂极简物理课" / "图版")
    for p in (VAULT / "七堂极简物理课" / "图版").glob("*"):
        if p.name.lower() in SKIP_IMG:
            p.unlink()


def prep_dice():
    work = VAULT / ".book-work-上帝掷骰子吗"
    print("== 上帝掷骰子吗")
    bodies = {f"{i:02d}": read_id(work, f"{i:02d}") for i in range(1, 19)}
    titles = [
        ("00", "01", "序"),
        ("01", "02", "黄金时代"),
        ("02", "03", "乌云"),
        ("03", "04", "火流星"),
        ("04", "05", "白云深处"),
        ("05", "06", "曙光"),
        ("06", "07", "殊途同归"),
        ("07", "08", "不确定性"),
        ("08", "09", "决战"),
        ("09", "10", "歧途"),
        ("10", "11", "回归经典"),
        ("11", "12", "不等式的判决"),
        ("12", "13", "新探险"),
        ("13", "15", "海森堡和德国原子弹计划"),
    ]
    items = []
    for nid, sid, title in titles:
        body = bodies[sid]
        if nid == "12":
            body = concat([bodies["13"], bodies["14"]])  # 新探险 + 尾声
        items.append({"id": nid, "title": title, "body": body})
    idx = rebuild(work, items)
    install_vault("上帝掷骰子吗", "曹天元", idx)
    extract_images(VAULT / "源书籍" / "上帝掷骰子吗_量子物理史话.epub", VAULT / "上帝掷骰子吗" / "图版")
    for p in (VAULT / "上帝掷骰子吗" / "图版").glob("*"):
        if p.name.lower() in SKIP_IMG:
            p.unlink()


def prep_gamow():
    work = VAULT / ".book-work-从一到无穷大"
    print("== 从一到无穷大")
    bodies = {f"{i:02d}": read_id(work, f"{i:02d}") for i in range(1, 24)}
    items = [
        {"id": "00", "title": "前言", "body": concat([bodies["02"], bodies["03"]])},
        {"id": "01", "title": "大数", "body": bodies["06"]},
        {"id": "02", "title": "自然数和人工数", "body": bodies["07"]},
        {"id": "03", "title": "空间的不寻常的性质", "body": bodies["09"]},
        {"id": "04", "title": "四维世界", "body": bodies["10"]},
        {"id": "05", "title": "时间和空间的相对性", "body": bodies["11"]},
        {"id": "06", "title": "下降的阶梯", "body": bodies["13"]},
        {"id": "07", "title": "现代炼金术", "body": bodies["14"]},
        {"id": "08", "title": "无序定律", "body": bodies["15"]},
        {"id": "09", "title": "生命之谜", "body": bodies["16"]},
        {"id": "10", "title": "不断扩展的视野", "body": bodies["18"]},
        {"id": "11", "title": "创世的年代", "body": bodies["19"]},
    ]
    idx = rebuild(work, items)
    install_vault("从一到无穷大", "乔治·伽莫夫", idx)
    extract_images(VAULT / "源书籍" / "从一到无穷大.epub", VAULT / "从一到无穷大" / "图版")
    for p in (VAULT / "从一到无穷大" / "图版").glob("*"):
        if p.name.lower() in SKIP_IMG:
            p.unlink()


def prep_bryson():
    work = VAULT / ".book-work-万物简史"
    print("== 万物简史")
    bodies = {f"{i:02d}": read_id(work, f"{i:02d}") for i in range(1, 43)}
    items = [{"id": "00", "title": "引言", "body": concat([bodies["03"], bodies["04"], bodies["05"]])}]
    mapping = [
        ("01", "07", "如何营造一个宇宙"),
        ("02", "08", "欢迎光临太阳系"),
        ("03", "09", "埃文斯牧师的宇宙"),
        ("04", "11", "事物的测定"),
        ("05", "12", "敲石头的人们"),
        ("06", "13", "势不两立的科学"),
        ("07", "14", "基本物质"),
        ("08", "16", "爱因斯坦的宇宙"),
        ("09", "17", "威力巨大的原子"),
        ("10", "18", "把铅撵出去"),
        ("11", "19", "马克老大的夸克"),
        ("12", "20", "大地在移动"),
        ("13", "22", "砰！"),
        ("14", "23", "地下的烈火"),
        ("15", "24", "美丽而危险"),
        ("16", "26", "孤独的行星"),
        ("17", "27", "进入对流层"),
        ("18", "28", "浩瀚的海洋"),
        ("19", "29", "生命的起源"),
        ("20", "30", "小生物的世界"),
        ("21", "31", "生命在延续"),
        ("22", "32", "多灾多难的生命进程"),
        ("23", "33", "丰富多彩的生命"),
        ("24", "34", "令人惊叹的细胞"),
        ("25", "35", "达尔文的非凡见解"),
        ("26", "36", "生命的物质"),
        ("27", "38", "冰河时代"),
        ("28", "39", "神秘的两足动物"),
        ("29", "40", "永不安分的类人猿"),
        ("30", "41", "一个星球，一次实验"),
    ]
    for nid, sid, title in mapping:
        items.append({"id": nid, "title": title, "body": bodies[sid]})
    idx = rebuild(work, items)
    install_vault("万物简史", "比尔·布莱森", idx)
    extract_images(VAULT / "源书籍" / "万物简史.epub", VAULT / "万物简史" / "图版")
    for p in (VAULT / "万物简史" / "图版").glob("*"):
        if p.name.lower() in SKIP_IMG:
            p.unlink()


def prep_dawkins():
    work = VAULT / ".book-work-自私的基因"
    print("== 自私的基因")
    bodies = {f"{i:02d}": read_id(work, f"{i:02d}") for i in range(1, 26)}
    preface = concat([bodies["01"], bodies["02"], bodies["03"], bodies["04"], bodies["05"], bodies["06"]])
    ch_titles = [
        ("01", "07", "为什么会有人呢？"),
        ("02", "08", "复制因子"),
        ("03", "09", "不朽的双螺旋"),
        ("04", "10", "基因机器"),
        ("05", "11", "进犯行为：稳定性和自私的机器"),
        ("06", "12", "基因种族"),
        ("07", "13", "计划生育"),
        ("08", "14", "代际之战"),
        ("09", "15", "两性战争"),
        ("10", "16", "你为我搔痒，我就骑在你的头上"),
        ("11", "17", "觅母：新的复制因子"),
        ("12", "18", "好人终有好报"),
        ("13", "19", "基因的延伸"),
        ("14", "20", "基因决定论与基因选择论"),
        ("15", "21", "对于完美化的制约"),
    ]
    items = [{"id": "00", "title": "前言", "body": preface}]
    for nid, sid, title in ch_titles:
        items.append({"id": nid, "title": title, "body": bodies[sid]})
    idx = rebuild(work, items)
    install_vault("自私的基因", "[英]理查德·道金斯", idx)
    extract_images(VAULT / "源书籍" / "自私的基因.epub", VAULT / "自私的基因" / "图版")
    for p in (VAULT / "自私的基因" / "图版").glob("*"):
        if p.name.lower() in SKIP_IMG:
            p.unlink()


def prep_complexity():
    work = VAULT / ".book-work-复杂"
    print("== 复杂")
    full = (work / "full_text.md").read_text(encoding="utf-8")
    # split on ## 第N章
    chunks = re.split(r"(?=^## 第\d+章)", full, flags=re.M)
    preface_parts = []
    chapters = []
    for chunk in chunks:
        m = re.match(r"^## 第(\d+)章[　\s]+(.+)$", chunk, re.M)
        if not m:
            # keep 前言
            if "前言" in chunk[:200] or chunk.startswith("# 前言") or "卡洛" in chunk[:80]:
                preface_parts.append(chunk)
            continue
        num = int(m.group(1))
        title = re.sub(r"!\[.*?\]\([^)]*\)", "", m.group(2))
        title = re.sub(r"\s+", " ", title).strip()
        chapters.append((num, title, chunk))
    # preface from original files 02+03+04
    bodies = {f"{i:02d}": read_id(work, f"{i:02d}") for i in range(1, 12)}
    preface = concat([bodies["02"], bodies["03"], bodies["04"]])
    # appendix fold into 19
    appendix = bodies["10"]
    by_num = {n: (t, b) for n, t, b in chapters}
    items = [{"id": "00", "title": "前言", "body": preface}]
    for n in range(1, 20):
        title, body = by_num[n]
        if n == 19:
            body = concat([body, appendix])
        items.append({"id": f"{n:02d}", "title": title, "body": body})
    idx = rebuild(work, items)
    install_vault("复杂", "[美]梅拉妮·米歇尔", idx)
    extract_images(VAULT / "源书籍" / "第一推动丛书·综合系列" / "复杂.epub", VAULT / "复杂" / "图版")
    for p in (VAULT / "复杂" / "图版").glob("*"):
        if p.name.lower() in SKIP_IMG or "note" in p.name.lower():
            p.unlink()


def main():
    prep_science()
    prep_seven()
    prep_dice()
    prep_gamow()
    prep_bryson()
    prep_dawkins()
    prep_complexity()
    print("DONE")


if __name__ == "__main__":
    main()
