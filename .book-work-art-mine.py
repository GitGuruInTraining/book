# -*- coding: utf-8 -*-
"""Mine 艺术的故事 artists from 图版 filenames + EPUB HTML captions."""
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path

VAULT = Path(r"D:\workspace\book")
PLATES = VAULT / "07 文学与艺术" / "艺术的故事" / "图版"
EPUB = VAULT / "源书籍" / "艺术的故事.epub"
OUT = VAULT / ".book-work-艺术的故事-artists.json"

SKIP_PREFIX = ("章尾补白",)
ANON_START = (
    "图", "出自", "一座", "一个", "一位", "一尊", "一件", "一组", "一幅",
    "雅典", "罗马", "巴黎", "伦敦", "威尼斯", "佛罗伦萨", "埃及", "中国",
    "拜占庭", "希腊", "伊斯兰", "日本", "印度", "波斯", "玛雅", "澳洲",
    "史前", "新石器", "旧石器", "洞窟", "教堂", "主教堂", "神庙", "陵墓",
    "墓室", "石棺", "镶嵌", "写本", "花毯", "地毯", "建筑", "风景", "肖像",
    "圣母", "基督", "耶稣", "十字架", "圣徒", "国王", "皇帝", "教皇",
)

# filename: 图123 艺术家 作品.jpg  OR 图123 作品.jpg
pat = re.compile(r"^图(\d+)\s+(.+)$")

from_plates = []
for p in sorted(PLATES.iterdir()):
    if not p.is_file() or p.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        continue
    stem = p.stem
    if stem.startswith(SKIP_PREFIX):
        continue
    m = pat.match(stem)
    if not m:
        continue
    num, rest = m.group(1), m.group(2).strip()
    from_plates.append((int(num), rest, p.name))

# EPUB html captions
captions = []
with zipfile.ZipFile(EPUB) as zf:
    for name in zf.namelist():
        if not name.lower().endswith((".xhtml", ".html", ".htm")):
            continue
        raw = zf.read(name).decode("utf-8", errors="ignore")
        # figcaption / alt / p after img
        for cap in re.findall(r"<figcaption[^>]*>(.*?)</figcaption>", raw, re.S | re.I):
            captions.append(re.sub(r"<[^>]+>", " ", cap))
        for alt in re.findall(r'alt="([^"]+)"', raw):
            captions.append(alt)

# parse artist from "图 N  Name  Title"
artist_works = defaultdict(list)
solo = []  # unattributed plates

def looks_like_artist(token: str) -> bool:
    t = token.strip()
    if len(t) < 2 or len(t) > 24:
        return False
    if t.startswith(ANON_START):
        return False
    if re.match(r"^\d", t):
        return False
    if "世纪" in t or "公元前" in t or "公元" in t:
        return False
    return True

# From filenames: first segment after 图N is often artist
for num, rest, fname in from_plates:
    # strip trailing year-ish
    parts = rest.split()
    if not parts:
        continue
    # Common pattern: Artist Work...  artist is 2-8 chars Chinese / with ·
    first = parts[0]
    # "图318的局部" type
    if "局部" in rest or first.endswith("的局部"):
        solo.append({"num": num, "rest": rest, "file": fname, "kind": "detail"})
        continue
    if looks_like_artist(first) and len(parts) >= 2:
        artist = first
        work = " ".join(parts[1:])
        artist_works[artist].append({"num": num, "work": work, "file": fname})
    else:
        solo.append({"num": num, "rest": rest, "file": fname, "kind": "anon"})

# also count existing 人物
exist = [p.stem for p in (VAULT / "07 文学与艺术" / "艺术的故事" / "人物").glob("*.md")]

report = {
    "plate_total": len(from_plates),
    "attributed_artists": len(artist_works),
    "existing_cards": exist,
    "missing_from_cards": sorted(set(artist_works) - set(exist)),
    "cards_not_in_plates": sorted(set(exist) - set(artist_works)),
    "artists": {
        k: {"n": len(v), "works": v[:8]}
        for k, v in sorted(artist_works.items(), key=lambda x: (-len(x[1]), x[0]))
    },
    "anon_sample": solo[:30],
    "anon_count": len(solo),
    "caption_count": len(captions),
    "caption_sample": [re.sub(r"\s+", " ", c)[:120] for c in captions[:15]],
}

OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("artists", len(artist_works), "anon", len(solo), "plates", len(from_plates))
print("missing", len(report["missing_from_cards"]))
for a, inf in list(report["artists"].items())[:40]:
    print(f"  {a:16} {inf['n']:3}  {inf['works'][0]['work'][:40]}")
