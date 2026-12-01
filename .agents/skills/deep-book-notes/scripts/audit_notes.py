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

BANNED_PHRASES = [
    "作者认为",
    "本章讨论了",
    "需要注意的是",
    "综上所述",
    "由此可见",
]


def collect_valid_targets(book_dir: Path, vault_root: Path | None) -> set[str]:
    targets = {book_dir.name}
    targets.update(p.stem for p in book_dir.glob("*.md"))
    for sub in ("章节", "概念", "术语"):
        d = book_dir / sub
        if d.is_dir():
            targets.update(p.stem for p in d.glob("*.md"))
    if vault_root and vault_root.is_dir():
        for sibling in vault_root.iterdir():
            if not sibling.is_dir() or sibling.name.startswith("."):
                continue
            targets.add(sibling.name)
            for sub in ("概念", "术语", "人物"):
                d = sibling / sub
                if d.is_dir():
                    targets.update(p.stem for p in d.glob("*.md"))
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


def audit_book(book_dir: Path, vault_root: Path | None, split_dir: Path | None) -> int:
    ch_dir = book_dir / "章节"
    if not ch_dir.is_dir():
        raise SystemExit(f"Error: chapter directory not found: {ch_dir}")

    valid_targets = collect_valid_targets(book_dir, vault_root)
    src_chars_map = load_source_chars(split_dir)
    files = sorted(ch_dir.glob("*.md"))
    issues = 0
    shuwaibu_count = 0
    ch_links_map: dict[str, set[str]] = {}

    print(f"Auditing: {book_dir} ({len(files)} chapters)")
    for f in files:
        text = f.read_text(encoding="utf-8")
        lines = len(text.splitlines())
        flags = []

        if not text.startswith("---\n"):
            flags.append("missing YAML frontmatter")
        if not re.search(r"^上一篇：", text, re.M):
            flags.append("missing navigation line")

        for sec in REQUIRED_SECTIONS:
            if not re.search(rf"(?m)^{re.escape(sec)}\s*$", text):
                flags.append(f"missing exact heading '{sec}'")

        for phrase in BANNED_PHRASES:
            if phrase in text:
                flags.append(f"banned phrase '{phrase}'")

        if "书外补" in text:
            shuwaibu_count += 1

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

        broken = []
        missing_embeds = []
        body_no_nav = re.sub(r"^上一篇：.*$", "", text, flags=re.M)
        body_targets: set[str] = set()
        for m_link in re.finditer(r"(!?)\[\[([^\]]+)\]\]", body_no_nav):
            is_embed, raw = m_link.group(1), m_link.group(2)
            target = raw.split("|", 1)[0].split("#", 1)[0].strip()
            if target and not is_embed:
                body_targets.add(target)
        ch_links_map[f.stem] = body_targets

        for m_link in re.finditer(r"(!?)\[\[([^\]]+)\]\]", text):
            is_embed, raw = m_link.group(1), m_link.group(2)
            target = raw.split("|", 1)[0].split("#", 1)[0].strip()
            if not target:
                continue
            if is_embed:
                embed_path = (f.parent / target).resolve()
                if not embed_path.is_file() and target not in valid_targets:
                    missing_embeds.append(target)
            elif target not in valid_targets:
                broken.append(target)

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

    for sub in ("概念", "术语"):
        c_dir = book_dir / sub
        if not c_dir.is_dir():
            continue
        for cf in sorted(c_dir.glob("*.md")):
            ctext = cf.read_text(encoding="utf-8")
            if "## 出现在" not in ctext:
                issues += 1
                print(f"  [FAIL] {sub}/{cf.name}: missing '## 出现在'")
                continue
            if sub == "概念":
                listed = {
                    raw.split("|", 1)[0].split("#", 1)[0].strip()
                    for raw in re.findall(r"\[\[([^\]]+)\]\]", ctext.split("## 出现在", 1)[1])
                }
                listed.discard(book_dir.name)
                actual = {cs for cs, lks in ch_links_map.items() if cf.stem in lks}
                missing_in_card = sorted(actual - listed)
                extra_in_card = sorted(listed - actual)
                if missing_in_card or extra_in_card:
                    issues += 1
                    print(
                        f"  [FAIL] {sub}/{cf.name}: 出现在 mismatch "
                        f"(missing={missing_in_card}, extra={extra_in_card})"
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
