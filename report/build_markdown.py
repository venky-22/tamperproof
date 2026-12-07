"""Convert report/report.html into a GitHub-readable Markdown copy of the paper (paper/<title>.md).

Standard library only. Usage: python report/build_markdown.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_docx import Node, TreeBuilder, norm  # noqa: E402  (shared HTML parser)

HERE = Path(__file__).resolve().parent
SRC = HERE / "report.html"
OUT = HERE.parent / "paper" / "TAMPERPROOF - Quoted Is Not Supported - Stress-Testing Evidence Checks for AI-Extracted Threat-Intelligence Claims.md"
IMG_PREFIX = "../report/"   # image paths relative to paper/


def wrap(marker: str, text: str) -> str:
    """Apply **/* markers without swallowing surrounding spaces."""
    if not text.strip():
        return text
    lead = text[: len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    return f"{lead}{marker}{text.strip()}{marker}{trail}"


def inline(node: Node, in_table: bool = False) -> str:
    out = []
    for c in node.children:
        if isinstance(c, str):
            out.append(norm(c))
            continue
        if c.tag == "br":
            out.append("<br>" if in_table else "  \n")
            continue
        inner = inline(c, in_table)
        if c.tag in ("b", "strong", "h4", "th"):
            out.append(wrap("**", inner))
        elif c.tag in ("i", "em"):
            out.append(wrap("*", inner))
        elif c.tag == "sup":
            out.append(f"<sup>{inner.strip()}</sup>")
        elif c.tag == "a" and c.attrs.get("href"):
            out.append(f"[{inner.strip()}]({c.attrs['href']})")
        elif c.tag == "code" or "mono" in c.classes:
            out.append(wrap("`", inner))
        else:
            out.append(inner)
    text = "".join(out)
    return text.replace("|", "\\|") if in_table else text


def clean(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()


def table(node: Node) -> str:
    rows = [[clean(inline(c, True)) for c in r.children if isinstance(c, Node) and c.tag in ("td", "th")]
            for r in node.find_all(lambda n: n.tag == "tr")]
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    head = [re.sub(r"^\*\*(.*)\*\*$", r"\1", h) for h in rows[0]]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * n]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def flow(node: Node) -> str:
    boxes = [b for b in node.children if isinstance(b, Node) and "box" in b.classes]
    heads, cells = [], []
    for b in boxes:
        h4 = b.find(lambda n: n.tag == "h4")
        heads.append(clean(h4.text()))
        rest = Node("div")
        rest.children = b.children[b.children.index(h4) + 1:]
        parts = []
        for c in rest.children:
            if isinstance(c, Node) and c.tag == "ul":
                parts += ["• " + clean(inline(li, True)) for li in c.children if isinstance(li, Node)]
            else:
                holder = Node("span")
                holder.children = [c]
                parts.append(inline(holder, True))
        cell = clean("".join(p if not p.startswith("• ") else "<br>" + p for p in parts))
        cells.append(re.sub(r"(<br>\s*)+", "<br>", cell).strip("<br>").strip())
    return "| " + " | ".join(heads) + " |\n|" + "---|" * len(heads) + "\n| " + " | ".join(cells) + " |"


class Converter:
    def __init__(self):
        self.out: list[str] = []
        self.ol = 0

    def block(self, c: Node) -> None:
        cls = c.classes
        if c.tag == "h2":
            self.out.append("## " + clean(c.text()))
        elif c.tag == "h3":
            self.out.append("### " + clean(c.text()))
        elif c.tag == "p":
            text = clean(inline(c))
            if "caption" in cls or "tcap" in cls:
                text = text if "**" in text else f"*{text}*"
            self.out.append(text)
        elif c.tag in ("ul", "ol"):
            items = [x for x in c.children if isinstance(x, Node) and x.tag == "li"]
            self.out.append("\n".join((f"{i}. " if c.tag == "ol" else "- ") + clean(inline(li))
                                      for i, li in enumerate(items, 1)))
        elif c.tag == "table":
            self.out.append(table(c))
        elif c.tag == "figure":
            img = c.find(lambda n: n.tag == "img")
            if img is not None:
                self.out.append(f"![{img.attrs.get('alt', 'figure')}]({IMG_PREFIX}{Path(img.attrs['src']).with_suffix('.png').name})")
            fl = c.find(lambda n: "flow" in n.classes)
            if fl is not None:
                self.out.append(flow(fl))
        elif "toc-box" in cls or "findings" in cls:
            paras = [clean(inline(p)) for p in c.children if isinstance(p, Node) and p.tag == "p"]
            self.out.append("\n>\n".join("> " + p for p in paras))
        elif "prompt" in cls:
            self.out.append("```text\n" + c.text().strip("\n") + "\n```")
        elif c.tag == "div":
            for cc in c.children:
                if isinstance(cc, Node):
                    self.block(cc)


def main() -> None:
    tb = TreeBuilder()
    tb.feed(SRC.read_text(encoding="utf-8"))
    body = tb.root.find(lambda n: n.tag == "body")
    page1 = body.find(lambda n: "page1" in n.classes)

    title = clean(" ".join(t for t in page1.find(lambda n: n.tag == "h1").children if isinstance(t, str)))
    parts = [f"# {title}"]
    authors = [a for a in page1.find(lambda n: "authors" in n.classes).children if isinstance(a, Node)]
    rows = []
    for a in authors:
        name = a.find(lambda n: n.tag == "b").text().strip()
        lines, cur = [], ""
        for x in a.children:
            if isinstance(x, Node) and x.tag == "b":
                continue
            if isinstance(x, Node) and x.tag == "br":
                lines.append(cur)
                cur = ""
            else:
                cur += x if isinstance(x, str) else x.text()
        lines.append(cur)
        rows.append((name, ", ".join(clean(l) for l in lines if clean(l))))
    parts.append("\n".join(f"**{n}**, {aff}  " for n, aff in rows).rstrip())
    parts.append("With **Apart Research**")
    fn = page1.find(lambda n: "footnote" in n.classes)
    parts.append("*" + clean(re.sub(r"^\s*<sup>1</sup>\s*", "", inline(fn))) + "*")
    parts.append("## Abstract")
    parts.append(clean(inline(page1.find(lambda n: "abstract" in n.classes).find(lambda n: n.tag == "p"))))

    conv = Converter()
    for c in body.children:
        if isinstance(c, Node) and "page1" not in c.classes:
            conv.block(c)
    md = "\n\n".join(parts + conv.out) + "\n"
    md = re.sub(r"\n{3,}", "\n\n", md)
    OUT.write_text(md, encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
