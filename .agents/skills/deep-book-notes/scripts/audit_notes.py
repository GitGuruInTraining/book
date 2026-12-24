#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit deep-book-notes chapters, concept cards, AI filler phrases, and wikilinks."""

import argparse
import json
import re
from pathlib import Path


REQUIRED_SECTIONS = [
    "## 本章概念",
    "## 边界与当下",
    "## 记下",
    "## 核对",
    "## 我的想法",
]

LITERARY_REQUIRED_SECTIONS = [
    "## 摘句",
    "## 人物与意象",
    "## 分歧与留白",
    "## 我的想法",
]

HISTORY_REQUIRED_SECTIONS = [
    "## 延伸词条",
    "## 脉络对照",
    "## 记下",
    "## 我的想法",
]

BANNED_PHRASES = [
    "作者认为",
    "本章讨论了",
    "需要注意的是",
    "综上所述",
    "由此可见",
    "本书指出",
    "该章探讨",
    "总而言之",
    "值得注意的是",
    "值得一提的是",
]

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"}


def collect_valid_targets(book_dir: Path, vault_root: Path | None) -> set[str]:
    targets = {book_dir.name}
    for p in book_dir.glob("*"):
        if p.is_file():
            targets.add(p.stem)
            targets.add(p.name)
    for sub in ("章节", "概念", "术语", "人物", "索引", "白板"):
        d = book_dir / sub
        if d.is_dir():
            for p in d.iterdir():
                if p.is_file():
                    targets.add(p.stem)
                    targets.add(p.name)
    if vault_root and vault_root.is_dir():
        book_roots: list[Path] = []
        for entry in vault_root.iterdir():
            if not entry.is_dir() or entry.name.startswith(".") or entry.name == "源书籍":
                continue
            if (entry / f"{entry.name}.md").is_file() or (entry / "章节").is_dir():
                book_roots.append(entry)
            else:
                for nested in entry.iterdir():
                    if nested.is_dir() and not nested.name.startswith("."):
                        if (nested / f"{nested.name}.md").is_file() or (nested / "章节").is_dir():
                            book_roots.append(nested)
        for sibling in book_roots:
            targets.add(sibling.name)
            for sub in ("章节", "概念", "术语", "人物"):
                d = sibling / sub
                if d.is_dir():
                    for p in d.glob("*.md"):
                        targets.add(p.stem)
    return targets


def load_source_chars(split_dir: Path | None) -> dict[str, int]:
    if not split_dir or not split_dir.is_dir():
        return {}
    idx_file = split_dir.parent / "split_index.json"
    if idx_file.is_file():
        items = json.loads(idx_file.read_text(encoding="utf-8"))
        return {str(x["id"]): int(x.get("chars", 0)) for x in items}
    out = {}
    for f in split_dir.glob("*.md"):
        m = re.match(r"(\d+)", f.name)
        if m:
            out[m.group(1)] = f.stat().st_size
    return out


def extract_section(text: str, heading: str, next_heading: str | None = None) -> str:
    pattern = rf"(?m)^{re.escape(heading)}\s*$"
    m = re.search(pattern, text)
    if not m:
        return ""
    rest = text[m.end():]
    if next_heading:
        m_next = re.search(rf"(?m)^{re.escape(next_heading)}\s*$", rest)
        if m_next:
            return rest[:m_next.start()]
    return rest


def analyze_prose(text: str, stop_headings: tuple[str, ...] = ("## 我的想法", "## 出现在")) -> tuple[int, float, int]:
    """Return (sentence_count, avg_sentence_len, short_le12_count) for narrative prose."""
    lines = text.splitlines()
    body: list[str] = []
    in_yaml = False
    in_code = False
    skip_section = False
    for idx, line in enumerate(lines):
        if idx == 0 and line.strip() == "---":
            in_yaml = True
            continue
        if in_yaml:
            if line.strip() == "---":
                in_yaml = False
            continue
        s = line.strip()
        if s in stop_headings:
            break
        if s.startswith("## "):
            skip_section = s in ("## 记下", "## 摘句")
            continue
        if skip_section:
            continue
        if s.startswith("```") or s.startswith("$$"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if (
            not s
            or s.startswith("#")
            or s.startswith("![[")
            or s.startswith("上一篇：")
            or s.startswith("> [!")
            or s.startswith("|")
            or s == "---"
            or re.match(r"^[-*]?\s*\[\[[^\]]+\]\]\s*$", s)
        ):
            continue
        if s.startswith("> "):
            s = s[2:].strip()
        s = s.strip("*_")
        body.append(s)

    sents = [
        x.strip(" *_-—「」『』“”‘’（）()•")
        for x in re.split(r"[。！？]+[」』”’）)\*]*|\n+", "\n".join(body))
    ]
    sents = [x for x in sents if len(re.sub(r"[\W_]+", "", x)) > 0]
    if not sents:
        return 0, 0.0, 0
    avg_len = sum(len(x) for x in sents) / len(sents)
    short_cnt = sum(1 for x in sents if len(x) <= 12)
    return len(sents), avg_len, short_cnt


def find_choppy_captions(text: str) -> list[str]:
    """Detect image captions split into choppy multi-sentence fragments."""
    lines = text.splitlines()
    choppy: list[str] = []
    for i, line in enumerate(lines):
        if not line.strip().startswith("![["):
            continue
        if i + 1 >= len(lines):
            continue
        cap = lines[i + 1].strip()
        if not cap:
            continue
        is_caption = (
            cap.startswith("*")
            or cap.startswith("_")
            or re.match(r"^(?:图|插图)\s*\d+", cap) is not None
        )
        if not is_caption:
            continue
        parts = [
            x.strip(" *_-—「」『』“”‘’（）()")
            for x in re.split(r"[。！？]+[」』”’）)\*]*", cap)
            if len(re.sub(r"[\W_]+", "", x)) > 0
        ]
        if len(parts) > 1 and any(len(p) <= 18 for p in parts):
            choppy.append(cap[:40])
    return choppy


def check_links_and_embeds(
    text: str, file_path: Path, valid_targets: set[str]
) -> tuple[list[str], list[str], set[str]]:
    broken: list[str] = []
    missing_embeds: list[str] = []
    embedded_names: set[str] = set()
    # Ignore syntax examples inside backtick code spans or fenced code blocks
    cleaned = re.sub(r"```.*?```", "", text, flags=re.S)
    cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
    for m_link in re.finditer(r"(!?)\[\[(.+?)\]\]", cleaned):
        is_embed, raw = m_link.group(1), m_link.group(2)
        target = raw.split("|", 1)[0].rstrip("\\").split("#", 1)[0].strip()
        if not target:
            continue
        if is_embed:
            embedded_names.add(Path(target).name)
            embed_path = (file_path.parent / target).resolve()
            if not embed_path.is_file() and target not in valid_targets:
                missing_embeds.append(target)
        elif target not in valid_targets:
            broken.append(target)
    return broken, missing_embeds, embedded_names


def audit_book(book_dir: Path, vault_root: Path | None, split_dir: Path | None) -> int:
    ch_dir = book_dir / "章节"
    if not ch_dir.is_dir():
        raise SystemExit(f"Error: chapter directory not found: {ch_dir}")

    is_phil_history = (
        (book_dir / "人物").is_dir()
        and (book_dir / "术语").is_dir()
        and not (book_dir / "概念").is_dir()
    )
    req_sections = (
        [s for s in REQUIRED_SECTIONS if s != "## 本章概念"]
        if is_phil_history
        else REQUIRED_SECTIONS
    )

    valid_targets = collect_valid_targets(book_dir, vault_root)
    src_chars_map = load_source_chars(split_dir)
    files = sorted(ch_dir.glob("*.md"))
    issues = 0
    shuwaibu_count = 0
    ch_links_map: dict[str, set[str]] = {}
    all_embedded_names: set[str] = set()

    print(f"Auditing: {book_dir} ({len(files)} chapters)")
    for f in files:
        text = f.read_text(encoding="utf-8")
        lines = len(text.splitlines())
        flags = []
        is_literary = bool(re.search(r"(?m)^mode:\s*文学\s*$", text))
        is_history = bool(re.search(r"(?m)^mode:\s*历史\s*$", text))
        if is_literary:
            ch_req_sections = LITERARY_REQUIRED_SECTIONS
        elif is_history:
            ch_req_sections = HISTORY_REQUIRED_SECTIONS
        else:
            ch_req_sections = req_sections

        if not text.startswith("---\n"):
            flags.append("missing YAML frontmatter")
        if not re.search(r"^上一篇：", text, re.M):
            flags.append("missing navigation line")

        for sec in ch_req_sections:
            if not re.search(rf"(?m)^{re.escape(sec)}\s*$", text):
                flags.append(f"missing exact heading '{sec}'")

        for phrase in BANNED_PHRASES:
            if phrase in text:
                flags.append(f"banned phrase '{phrase}'")

        if "书外补" in text:
            shuwaibu_count += 1

        if is_literary:
            zj_part = extract_section(text, "## 摘句", "## 人物与意象")
            if zj_part:
                quote_lines = [l for l in zj_part.splitlines() if l.strip().startswith("> ") and not l.strip().startswith("> [!")]
                if len(quote_lines) < 2:
                    flags.append(f"## 摘句 should include >= 2 verbatim '>' quote lines (found {len(quote_lines)})")
            fq_part = extract_section(text, "## 分歧与留白", "## 我的想法")
            if fq_part:
                fq_bullets = [l for l in fq_part.splitlines() if l.strip().startswith("- ")]
                if len(fq_bullets) < 2:
                    flags.append(f"## 分歧与留白 should use >= 2 '- ' bullets (found {len(fq_bullets)})")
        elif is_history:
            ml_part = extract_section(text, "## 脉络对照", "## 记下")
            if ml_part:
                ml_bullets = [l for l in ml_part.splitlines() if l.strip().startswith("- ")]
                if len(ml_bullets) < 2:
                    flags.append(f"## 脉络对照 should use >= 2 '- ' bullets (found {len(ml_bullets)})")
            jx_part = extract_section(text, "## 记下", "## 我的想法")
            if jx_part:
                bullets = [l for l in jx_part.splitlines() if l.strip().startswith("- ")]
                if len(bullets) < 3:
                    flags.append(f"## 记下 should use '- ' bullets (found {len(bullets)})")
        else:
            bj_part = extract_section(text, "## 边界与当下", "## 记下")
            if bj_part:
                if "**前提边界" not in bj_part:
                    flags.append("missing '**前提边界**' in 边界与当下")
                if not any(k in bj_part for k in ("**当代变形", "**当代残留", "**现代变形")):
                    flags.append("missing '**当代变形**' in 边界与当下")

            jx_part = extract_section(text, "## 记下", "## 核对")
            if jx_part:
                bullets = [l for l in jx_part.splitlines() if l.strip().startswith("- ")]
                if len(bullets) < 3:
                    flags.append(f"## 记下 should use '- ' bullets (found {len(bullets)})")

            he_part = extract_section(text, "## 核对", "## 我的想法")
            if he_part:
                q_lines = re.findall(r"^\d+\.\s+(.+)$", he_part, re.M)
                open_q = sum(1 for q in q_lines if "开放题" in q or "不设标准答案" in q)
                closed_q = len(q_lines) - open_q
                answers = len(re.findall(r"^>\s*\[!question\]-\s*参考", he_part, re.M))
                if len(q_lines) < 3:
                    flags.append(f"too few quiz questions ({len(q_lines)})")
                if len(q_lines) > 5:
                    flags.append(f"too many quiz questions ({len(q_lines)} > 5)")
                if open_q < 1:
                    flags.append("missing open-ended quiz question")
                if answers < closed_q:
                    flags.append(f"quiz answers ({answers}) < closed questions ({closed_q})")

        m = re.match(r"(\d+)", f.name)
        if m:
            num = m.group(1)
            src_len = src_chars_map.get(num) or src_chars_map.get(num.lstrip("0") or "0", 0)
            if src_len > 8000 and lines < 60:
                flags.append(f"too short ({lines} lines for {src_len} source chars)")

        n_sents, avg_len, short_cnt = analyze_prose(text)
        if n_sents >= 10:
            short_pct = short_cnt / n_sents
            if avg_len < 36.0:
                flags.append(f"telegraphic prose (avg {avg_len:.1f} chars/sent < 36)")
            if short_pct > 0.15:
                flags.append(
                    f"too many clipped sentences <=12 chars ({short_cnt}/{n_sents} = {short_pct:.1%})"
                )

        choppy_caps = find_choppy_captions(text)
        if choppy_caps:
            flags.append(f"choppy image captions ({len(choppy_caps)}, e.g. '{choppy_caps[0]}')")

        body_no_nav = re.sub(r"^上一篇：.*$", "", text, flags=re.M)
        body_targets: set[str] = set()
        for m_link in re.finditer(r"(!?)\[\[(.+?)\]\]", body_no_nav):
            is_embed, raw = m_link.group(1), m_link.group(2)
            target = raw.split("|", 1)[0].split("#", 1)[0].strip()
            if target and not is_embed:
                body_targets.add(target)
        ch_links_map[f.stem] = body_targets

        broken, missing_embeds, embedded_names = check_links_and_embeds(text, f, valid_targets)
        all_embedded_names.update(embedded_names)

        if broken:
            flags.append(f"broken wikilinks: {sorted(set(broken))}")
        if missing_embeds:
            flags.append(f"missing embeds: {sorted(set(missing_embeds))}")

        if flags:
            issues += 1
            print(f"  [FAIL] {f.name} (L{lines}): {'; '.join(flags)}")
        else:
            print(f"  [OK]   {f.name} (L{lines})")

    if files and shuwaibu_count == 0:
        issues += 1
        print("  [FAIL] Book has 0 '书外补' callouts across all chapters")

    # Audit MOC / root markdown files
    for mf in sorted(book_dir.glob("*.md")):
        mtext = mf.read_text(encoding="utf-8")
        m_flags: list[str] = []
        for phrase in BANNED_PHRASES:
            if phrase in mtext:
                m_flags.append(f"banned phrase '{phrase}'")
        m_broken, m_missing, m_emb = check_links_and_embeds(mtext, mf, valid_targets)
        all_embedded_names.update(m_emb)
        if m_broken:
            m_flags.append(f"broken wikilinks: {sorted(set(m_broken))}")
        if m_missing:
            m_flags.append(f"missing embeds: {sorted(set(m_missing))}")
        mn, mavg, mshort = analyze_prose(mtext)
        if mn >= 4 and mavg < 32.0:
            m_flags.append(f"telegraphic MOC prose (avg {mavg:.1f} chars/sent < 32)")
        if m_flags:
            issues += 1
            print(f"  [FAIL] {mf.name}: {'; '.join(m_flags)}")

    for sub in ("概念", "术语"):
        c_dir = book_dir / sub
        if not c_dir.is_dir():
            continue
        for cf in sorted(c_dir.glob("*.md")):
            ctext = cf.read_text(encoding="utf-8")
            c_flags: list[str] = []
            for phrase in BANNED_PHRASES:
                if phrase in ctext:
                    c_flags.append(f"banned phrase '{phrase}'")
            cbroken, cmissing, cemb = check_links_and_embeds(ctext, cf, valid_targets)
            all_embedded_names.update(cemb)
            if cbroken:
                c_flags.append(f"broken wikilinks: {sorted(set(cbroken))}")
            if cmissing:
                c_flags.append(f"missing embeds: {sorted(set(cmissing))}")
            cn, cavg, cshort = analyze_prose(ctext)
            if sub == "概念" and cn >= 3:
                if cavg < 32.0:
                    c_flags.append(f"telegraphic prose (avg {cavg:.1f} chars/sent < 32)")
                if cshort / cn > 0.25:
                    c_flags.append(f"too many clipped sentences <=12 chars ({cshort}/{cn})")
            if "## 出现在" not in ctext:
                c_flags.append("missing '## 出现在'")
            elif sub == "概念":
                listed = {
                    raw.split("|", 1)[0].split("#", 1)[0].strip()
                    for raw in re.findall(r"\[\[([^\]]+)\]\]", ctext.split("## 出现在", 1)[1])
                }
                listed.discard(book_dir.name)
                actual = {cs for cs, lks in ch_links_map.items() if cf.stem in lks}
                missing_in_card = sorted(actual - listed)
                extra_in_card = sorted(listed - actual)
                if missing_in_card or extra_in_card:
                    c_flags.append(f"出现在 mismatch (missing={missing_in_card}, extra={extra_in_card})")
            if c_flags:
                issues += 1
                print(f"  [FAIL] {sub}/{cf.name}: {'; '.join(c_flags)}")

    # Audit timeline-linked 人物/ cards when present (only cards using stage: schema)
    p_dir = book_dir / "人物"
    if p_dir.is_dir():
        for pf in sorted(p_dir.glob("*.md")):
            ptext = pf.read_text(encoding="utf-8")
            if not re.search(r"(?m)^stage:\s*.+$", ptext):
                continue
            p_flags: list[str] = []
            for req_key in ("stage", "period", "chapter", "role", "predecessor"):
                if not re.search(rf"(?m)^{req_key}:\s*.+$", ptext):
                    p_flags.append(f"missing YAML '{req_key}'")
            for phrase in BANNED_PHRASES:
                if phrase in ptext:
                    p_flags.append(f"banned phrase '{phrase}'")
            pbroken, pmissing, pemb = check_links_and_embeds(ptext, pf, valid_targets)
            all_embedded_names.update(pemb)
            if pbroken:
                p_flags.append(f"broken wikilinks: {sorted(set(pbroken))}")
            if pmissing:
                p_flags.append(f"missing embeds: {sorted(set(pmissing))}")
            pn, pavg, pshort = analyze_prose(ptext)
            if pn >= 3 and pavg < 36.0:
                p_flags.append(f"telegraphic prose (avg {pavg:.1f} chars/sent < 36)")
            if p_flags:
                issues += 1
                print(f"  [FAIL] 人物/{pf.name}: {'; '.join(p_flags)}")

    # Audit image coverage: all plates in 图版/ or images/ must be embedded
    for img_sub in ("图版", "images"):
        img_dir = book_dir / img_sub
        if not img_dir.is_dir():
            continue
        disk_imgs = sorted(
            f.name for f in img_dir.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTS
        )
        unused = [name for name in disk_imgs if name not in all_embedded_names]
        if unused:
            issues += 1
            sample = ", ".join(unused[:5])
            more = f" ... (+{len(unused) - 5} more)" if len(unused) > 5 else ""
            print(
                f"  [FAIL] {img_sub}/: {len(unused)}/{len(disk_imgs)} unembedded image(s): "
                f"{sample}{more}"
            )

    print(f"Summary: {len(files)} chapters checked, {issues} issue(s) found.")
    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit Obsidian deep book notes.")
    parser.add_argument("book_dir", type=Path, help="Book directory containing 章节/ and 概念/")
    parser.add_argument("--vault-root", type=Path, default=None, help="Vault root for cross-book link checks")
    parser.add_argument("--split-dir", type=Path, default=None, help="Original chapters_split directory")
    args = parser.parse_args()

    issues = audit_book(args.book_dir, args.vault_root, args.split_dir)
    raise SystemExit(1 if issues else 0)


if __name__ == "__main__":
    main()
