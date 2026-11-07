import zipfile
import re
import html
from pathlib import Path

p = Path(r"D:\workspace\book\简单的逻辑学\简单的逻辑学.epub")
out = Path(r"D:\workspace\book\_formulas.txt")
chunks = []

with zipfile.ZipFile(p) as z:
    names = [n for n in z.namelist() if n.endswith(".xhtml")]
    for n in names:
        data = z.read(n).decode("utf-8")
        fei = list(re.finditer(r'class="fei\d"', data))
        keys = ["A→B", "A·B", "AvB", "所以，", "S 是", "所有", "没有"]
        if fei:
            chunks.append(f"\n\n===== {n} fei={len(fei)} =====\n")
            # extract fei paragraphs with some context
            for m in fei:
                start = data.rfind("<p", 0, m.start())
                end = data.find("</p>", m.end())
                para = data[start : end + 4] if start >= 0 and end >= 0 else data[m.start() - 80 : m.start() + 200]
                text = re.sub(r"<[^>]+>", "", para)
                text = html.unescape(text)
                chunks.append(text + "\n")
        elif any(k in data for k in ["A→B", "A·B", "AvB", "-A", "→B"]):
            chunks.append(f"\n\n===== maybe {n} =====\n")

# also dump all formula-ish lines from stripped chapter 3-5
with zipfile.ZipFile(p) as z:
    for n in z.namelist():
        if not n.endswith(".xhtml"):
            continue
        data = z.read(n).decode("utf-8")
        text = re.sub(r"<br\s*/?>", "\n", data, flags=re.I)
        text = re.sub(r"</p>", "\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", "", text)
        text = html.unescape(text)
        if any(k in text for k in ["A·B", "AvB", "A→B", "所以，A", "所以，B", "-A", "-B"]):
            chunks.append(f"\n\n***** FULL HITS {n} *****\n")
            for i, line in enumerate(text.splitlines()):
                line = line.strip()
                if any(k in line for k in ["A·B", "AvB", "A→B", "所以，", "-A", "-B", "S是", "大项", "小项", "中项", "前件", "后件"]):
                    chunks.append(f"{i}: {line}\n")

out.write_text("".join(chunks), encoding="utf-8")
print("wrote", out, "bytes", out.stat().st_size)
