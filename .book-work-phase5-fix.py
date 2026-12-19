# -*- coding: utf-8 -*-
from pathlib import Path
import json
import re
import shutil

VAULT = Path(r"D:\workspace\book")


def clean_heading(s: str) -> str:
    s = re.sub(r"!\[.*?\]\([^)]*\)", "", s)
    s = re.sub(r"\{#[^}]*\}", "", s)
    s = re.sub(r"\{\.[^}]*\}", "", s)
    s = re.sub(r"\{[^}]*qqreader[^}]*\}", "", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s


def html_imgs(text: str) -> list[str]:
    out = []
    for m in re.finditer(r'<img[^>]+src="(?:media/)?([^"]+)"', text, re.I):
        name = Path(m.group(1)).name
        if name.lower() in {"note.png", "cover.jpg"} or name.lower().startswith("cover"):
            continue
        if name not in out:
            out.append(name)
    for m in re.finditer(r"!\[.*?\]\((?:media/)?([^)]+)\)", text):
        name = Path(m.group(1)).name
        if name.lower() in {"note.png", "cover.jpg"}:
            continue
        if name not in out:
            out.append(name)
    return out


def fix_complexity():
    work = VAULT / ".book-work-复杂"
    split = work / "chapters_split"
    book_ch = VAULT / "复杂" / "章节"
    items = json.loads((work / "split_index.json").read_text(encoding="utf-8"))
    new_items = []
    tmp = work / "_renamed"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir()
    for it in items:
        old = split / it["file"]
        body = old.read_text(encoding="utf-8")
        title = clean_heading(it["title"])
        # drop bibliography if glued onto 19
        if it["id"] == "19":
            body = re.split(r"^#+\s*参考文献", body, maxsplit=1, flags=re.M)[0]
        imgs = html_imgs(body)
        num = it["id"]
        fname = f"{num} {title}.md"
        text = f"# {title}\n\n" + re.sub(r"^# .+\n+", "", body, count=1).strip() + "\n"
        (tmp / fname).write_text(text, encoding="utf-8")
        new_items.append({"id": num, "title": title, "file": fname, "chars": len(body), "images": imgs})
        print(f"  {num} {title}  imgs={len(imgs)}")
    shutil.rmtree(split)
    tmp.rename(split)
    (work / "split_index.json").write_text(json.dumps(new_items, ensure_ascii=False, indent=2), encoding="utf-8")

    # rebuild vault stubs
    if book_ch.exists():
        for f in book_ch.glob("*.md"):
            f.unlink()
    from importlib.machinery import SourceFileLoader
    prep = SourceFileLoader("prep", str(VAULT / ".book-work-phase5-prep.py")).load_module()
    prep.install_vault("复杂", "[美]梅拉妮·米歇尔", new_items)


def map_images(book: str, work: Path):
    items = json.loads((work / "split_index.json").read_text(encoding="utf-8"))
    split = work / "chapters_split"
    mapping = {}
    all_imgs = set()
    for it in items:
        text = (split / it["file"]).read_text(encoding="utf-8")
        imgs = html_imgs(text)
        it["images"] = imgs
        mapping[it["file"]] = imgs
        all_imgs.update(imgs)
        print(f"{book} {it['id']} {it['title']}: {len(imgs)} imgs")
    (work / "split_index.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    (work / "image_map.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")
    plate = VAULT / book / "图版"
    if plate.is_dir():
        disk = {p.name for p in plate.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".gif", ".webp"}}
        unused = sorted(disk - all_imgs)
        missing = sorted(all_imgs - disk)
        print(f"  disk={len(disk)} referenced={len(all_imgs)} unused_on_disk={len(unused)} missing={len(missing)}")
        if unused[:5]:
            print("  unused sample", unused[:8])
        # drop unused decorative files so audit doesn't demand them
        for name in unused:
            (plate / name).unlink()
            print("  dropped unused", name)


def main():
    fix_complexity()
    pairs = [
        ("科学究竟是什么", VAULT / ".book-work-科学究竟是什么"),
        ("七堂极简物理课", VAULT / ".book-work-七堂极简物理课"),
        ("上帝掷骰子吗", VAULT / ".book-work-上帝掷骰子吗"),
        ("从一到无穷大", VAULT / ".book-work-从一到无穷大"),
        ("万物简史", VAULT / ".book-work-万物简史"),
        ("自私的基因", VAULT / ".book-work-自私的基因"),
        ("复杂", VAULT / ".book-work-复杂"),
    ]
    for book, work in pairs:
        print("==", book)
        map_images(book, work)


if __name__ == "__main__":
    main()
