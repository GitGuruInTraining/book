---
name: deep-book-notes
description: >-
  Create or upgrade Obsidian book reading companion notes from EPUB/PDF files or
  existing vault chapters. Use when the user wants to dissect a book or rewrite
  book notes into structured Chinese Obsidian chapters featuring causal argument
  arcs, concrete examples, cross-book concept cards, critical checks (书外补),
  validity limits (边界与当下), active-recall quizzes (核对), and personal
  reflection prompts (我的想法).
---

# Deep Book Notes

将书籍原文或已有书库笔记拆解、改写为 **Obsidian 伴读与主动思考底稿**。笔记的定位是**帮读者读懂原书、核对机制、激发个人思考的脚手架**，而不是“代替读原著的摘要”。

## 核心原则

1. **先抓因果骨架，不复读原书目录**：每章合并成 2–5 条连贯论证弧，不把每两段切成碎节。
2. **直觉与证据先行，禁绝 AI 腔与电报体**：口语化、有来有往的完整句子，先讲机制后给名词，保留原书可复述的案例、数字、人物与短引文；禁止「作者认为」「本章讨论了」「需要注意的是」「综上所述」「由此可见」「本书指出」「该章探讨」「总而言之」「值得注意的是」「值得一提的是」，同时禁止把短句砍成缺少主语和因果关节的“电报/提纲体”或两截断句图注（确保平均句长顺畅、没读过原书也能顺畅读懂）。
3. **不把经典当圣经**：遇到作者明显笔误、概念偷换或时代局限，用 `书外补` 点破；每章固定写 `## 边界与当下`。
4. **留出自己的脑子**：`## 核对` 末尾固定带 1 道无标准答案的开放迁移题，文末固定留 `## 我的想法`，专放 AI 无法复刻的真实处境联想与反驳。

## 工作流

### 阶段 0：判断输入模式
- **新书拆解**（输入为 `.epub` / `.pdf` / 纯文本）：进入阶段 1，先抽取原文并建 stub。
- **已有笔记改写升级**（已有 `<book>/章节/*.md` 与拆分原文）：跳过建 stub，直接读取每章原文切片与现有章节 YAML/概念卡列表，进入阶段 2。

### 阶段 1：原文提取与防重扫描
1. 对 EPUB 文件，运行 [extract_book.py](./scripts/extract_book.py) 抽出干净 Markdown 全文并按目录/标题切片，必要时加 `--stubs --category "<领域名>"`（若为小说、戏剧、诗歌等想象文学，加 `--mode 文学`）在对应分类文件夹（`01 思维与方法`–`09 数理与科学`）下直接生成 `<VaultRoot>/<分类目录>/<BookTitle>/`、MOC 首页、`<book>/章节/*.md` 及 `<book>/概念/` 目录：
   ```bash
   python scripts/extract_book.py "<input.epub>" "<work_dir>" --book "<BookTitle>" --vault-root "<VaultRoot>" --category "<领域名>" --stubs
   ```
   PDF 文件先用 `pdftotext`（或分页读取工具）抽取文本并按章节边界写入 `chapters_split/`。
2. 扫描 `<BookDir>/概念/` 以及关联书目的 `概念/` 或 `术语/` 目录，列出**库内已有的概念卡白名单**（同一概念直接 `[[wikilink]]` 复用，禁止重开同名卡）。

### 阶段 2：按体裁定刀法
开始动笔前，先读 [book-type-adapters.md](./references/book-type-adapters.md)，根据书的类别调整切法：
- **社科/哲学论证**：追问“约束—激励—意外后果”或“问题是怎么逼出这一步推论的”；
- **审美/艺术史**：重形式演变、代表作品图景与时代心境，不硬套机械因果；
- **历史/大叙事**：抓时空尺度对照、分叉节点与微观个人命运；
- **数理/统计/工具**：先一句话讲透几何或生活直觉，再落到公式意义与反直觉陷阱；
- **文学/戏剧/诗歌**（章节 YAML 标 `mode: 文学`）：走文学伴读结构——重舞台与人物坐标、诗体语言质感、**`## 摘句` 原文名句摘录**与**`## 分歧与留白` 多义张力**，不硬拆概念卡、不套 `前提边界 / 当代变形`、不出带标准答案的考题。

### 阶段 3：逐章精写（务必核对原文）
1. 严格遵循 [note-style.md](./references/note-style.md) 的结构合同与文风红线，格式对标 [sample-chapter.md](./examples/sample-chapter.md)。
2. 批量处理多章时，**每批先完整读取对应章节的原书切片**再写笔记，绝不凭印象编造原书人名、年份、数据或引文。
3. **100% 全图版嵌入与流畅图注**：只要 `<BookDir>/图版/` 或 `<BookDir>/images/` 存在提取图版，**每一张图版都必须**用 `![[../图版/...]]` 或 `![[../images/...]]` 嵌入正文对应论述位置，严禁漏嵌或集中堆在文末；每张图配一句完整连贯的画面/情境图注（严禁把年份与感想劈成两截断句）。
4. 保留原文件 YAML frontmatter（若为改写模式，保持 `title`、`chapter`、`prev`、`next`、`aliases`、`status` 不动）。

### 阶段 4：概念卡与 MOC 首页
1. 只给**能跨章反复复用**的核心词开卡（每本约 8–16 张），写入 `<BookDir>/概念/<词>.md`；仅在本章用一次的小词在 `## 本章概念` 中注明“不成卡”。概念卡的 `## 出现在` 必须与各章正文/概念栏中的 `[[词]]` 引用严格双向对齐（漏列或多列都要补齐）。
2. 更新 `<BookDir>/<BookTitle>.md` MOC 首页：在 YAML 中补齐规范的 `category`（9 大主类之一：`思维与方法`、`哲学与思想`、`社会与田野`、`政治与法治`、`经济与商业`、`历史与演进`、`文学与艺术`、`心理与行为`、`数理与科学`）与 `domains` 跨界标签列表，确保新书自动进入根目录 `全库书目.base` 动态书架；正文包含一句话全书定位、阅读盯法、各章功能导航表与核心概念导览。**若属历史进程、长时段演化、艺术史或哲学史类书目（如通史、进化史、美术史、思想史）**，还必须在分章表前增设 **`## 历史进程时间线与阶段总览`**：把散落章节归并成 5–9 个清晰阶段，并用「大致年代＋上一站留下的难题＋这一阶段做了什么突破／代表人物与作品＋对应章回（可加跨书对照）」串联成问题演进链，避免读者在几十章人物与年代里迷失长线脉络（写作规范见 [note-style.md](./references/note-style.md) 第四节）。完成后同步把书目记入 `笔记转换进度.md` 对应领域小节。

### 阶段 5：自动化审计验收
运行 [audit_notes.py](./scripts/audit_notes.py) 校验整本书，全部通过后才算完成（如为临时提取，验收通过后再按需清理 `.book-work-*`）：
```bash
python scripts/audit_notes.py "<BookDir>" --vault-root "<VaultRoot>" --split-dir "<work_dir>/chapters_split"
```
检查项包括：必备结构区块（常规书目精确匹配 `## 边界与当下` 及其 `- **前提边界**` / `- **当代变形**` 子项、`## 记下` 列表格式、`## 我的想法` 与 `核对` 问答配对；`mode: 文学` 书目则匹配 `## 摘句` 原文引句、`## 人物与意象`、`## 分歧与留白` 与 `## 我的想法`）、全书至少包含实质 `书外补` 校验、10 项禁用 AI 套话检查、全库 `[[wikilink]]` 零断链、**`图版/` 与 `images/` 100% 嵌入零遗漏**、**电报体短碎句与断句图注拦截**、**MOC 与 `概念/` 卡片正文扫描及 `## 出现在` 双向一致**，以及相对原文篇幅 sanity。
