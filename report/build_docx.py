"""Fill the Apart submission template (.docx) with the content of report/report.html.

Standard library only. Usage:
    python report/build_docx.py [template.docx]
The template defaults to report/template/apart_submission_template.docx; output goes to paper/. The template's title block, author table, abstract box,
sprint footnote, fonts and styles are kept; everything from "1. Introduction" onward is rebuilt.
"""
from __future__ import annotations

import re
import struct
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
SRC = HERE / "report.html"
OUT = HERE.parent / "paper" / "TAMPERPROOF - Quoted Is Not Supported - Stress-Testing Evidence Checks for AI-Extracted Threat-Intelligence Claims.docx"
FONT = "Old Standard TT"
MONO = "Courier New"
VOID = {"br", "img", "meta", "hr", "link", "input"}
BODY_PT = 10.5          # body text size (template default is 11pt)
BULLET_NUM = 3            # template numbering: "-" bullets
ORDERED_NUMS = [5, 1]     # template numbering: decimal lists, used in order of appearance
EMU = 914400


# ------------------------------------------------------------------ HTML tree
class Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs or {}), parent, []

    @property
    def classes(self):
        return set(self.attrs.get("class", "").split())

    def find_all(self, pred):
        for c in self.children:
            if isinstance(c, Node):
                if pred(c):
                    yield c
                yield from c.find_all(pred)

    def find(self, pred):
        return next(self.find_all(pred), None)

    def text(self):
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self.cur = Node("root")

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


# ------------------------------------------------------------------ XML pieces
class Ctx:
    def __init__(self, rels_start):
        self.rels = []          # (rId, type, target, external)
        self.next_rel = rels_start
        self.media = []         # (name, bytes)
        self.ol_used = 0
        self.pic_id = 100

    def rel(self, kind, target, external=False):
        rid = f"rIdT{self.next_rel}"
        self.next_rel += 1
        self.rels.append((rid, kind, target, external))
        return rid


HYPER = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
IMAGE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"


def rpr(bold=False, italic=False, sup=False, mono=False, size=None, color=None, underline=False):
    f = MONO if mono else FONT
    out = [f'<w:rFonts w:ascii="{f}" w:cs="{f}" w:eastAsia="{f}" w:hAnsi="{f}"/>']
    if bold:
        out.append('<w:b w:val="1"/><w:bCs w:val="1"/>')
    if italic:
        out.append('<w:i w:val="1"/><w:iCs w:val="1"/>')
    if color:
        out.append(f'<w:color w:val="{color}"/>')
    if size:
        hp = int(round(size * 2))
        out.append(f'<w:sz w:val="{hp}"/><w:szCs w:val="{hp}"/>')
    if underline:
        out.append('<w:u w:val="single"/>')
    if sup:
        out.append('<w:vertAlign w:val="superscript"/>')
    return "<w:rPr>" + "".join(out) + "</w:rPr>"


def run(text, **fmt):
    return f'<w:r>{rpr(**fmt)}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def ppr(style=None, keep_next=False, page_before=False, num=None, border_left=None, border_top=None,
        shade=None, before=0, after=120, line=264, ind_left=None, ind_right=None, hanging=None, jc="both"):
    out = []
    if style:
        out.append(f'<w:pStyle w:val="{style}"/>')
    if keep_next:
        out.append("<w:keepNext/>")
    if page_before:
        out.append("<w:pageBreakBefore/>")
    if num is not None:
        out.append(f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{num}"/></w:numPr>')
    if border_left or border_top:
        b = "<w:pBdr>"
        if border_top:
            b += f'<w:top w:val="single" w:sz="{border_top[0]}" w:space="4" w:color="{border_top[1]}"/>'
        if border_left:
            b += f'<w:left w:val="single" w:sz="{border_left[0]}" w:space="8" w:color="{border_left[1]}"/>'
        out.append(b + "</w:pBdr>")
    if shade:
        out.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>')
    out.append(f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>')
    if ind_left is not None or hanging is not None or ind_right is not None:
        a = f' w:left="{ind_left or 0}"'
        if ind_right is not None:
            a += f' w:right="{ind_right}"'
        if hanging is not None:
            a += f' w:hanging="{hanging}"'
        out.append(f"<w:ind{a}/>")
    if jc:
        out.append(f'<w:jc w:val="{jc}"/>')
    return "<w:pPr>" + "".join(out) + "</w:pPr>"


def para(runs, **kw):
    return f"<w:p>{ppr(**kw)}{runs}</w:p>"


def page_break():
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


# ------------------------------------------------------------------ inline conversion
def norm(s):
    return re.sub(r"\s+", " ", s)


def inline(node, ctx, fmt, preserve=False):
    parts = []
    for c in node.children:
        if isinstance(c, str):
            if preserve:
                lines = c.split("\n")
                for i, line in enumerate(lines):
                    if i:
                        parts.append("<w:r><w:br/></w:r>")
                    if line:
                        parts.append(run(line, **fmt))
            else:
                t = norm(c)
                if t:
                    parts.append(run(t, **fmt))
            continue
        f = dict(fmt)
        if c.tag in ("b", "strong", "h4", "th"):
            f["bold"] = True
        if c.tag in ("i", "em"):
            f["italic"] = True
        if c.tag == "sup":
            f["sup"] = True
        if c.tag == "code" or "mono" in c.classes:
            f["mono"] = True
            f["size"] = (fmt.get("size") or 11) - 1.5
        if "tag" in c.classes and "m" in c.classes:
            f["color"] = "1757AC"
        if c.tag == "br":
            parts.append("<w:r><w:br/></w:r>")
            continue
        if c.tag == "a" and c.attrs.get("href"):
            rid = ctx.rel(HYPER, c.attrs["href"], external=True)
            f2 = dict(f, color="1155CC", underline=True)
            parts.append(f'<w:hyperlink r:id="{rid}">' + run(norm(c.text()), **f2) + "</w:hyperlink>")
            continue
        parts.append(inline(c, ctx, f, preserve))
    return "".join(parts)


def trim(xml_runs):
    """Strip leading/trailing whitespace of the first/last text run."""
    m = re.search(r'<w:t xml:space="preserve">', xml_runs)
    if m:
        rest = xml_runs[m.end():]
        xml_runs = xml_runs[:m.end()] + rest.lstrip()
    idx = xml_runs.rfind('<w:t xml:space="preserve">')
    if idx >= 0:
        end = xml_runs.index("</w:t>", idx)
        xml_runs = xml_runs[:idx] + xml_runs[idx:end].rstrip() + xml_runs[end:]
    return xml_runs


# ------------------------------------------------------------------ blocks
def heading(text, level):
    if level == 2:
        p = ppr(style="Heading2", keep_next=True, before=200, after=0, line=360, jc=None)
        return f'<w:p>{p}{run(norm(text).strip(), bold=True, color="434343", size=14)}</w:p>'
    p = ppr(style="Heading3", keep_next=True, before=200, after=60, jc=None)
    return f'<w:p>{p}{run(norm(text).strip(), bold=True, color="666666", size=13)}</w:p>'


def col_widths(rows, total=9360):
    n = max(len(r) for r in rows)
    lens = [0] * n
    for r in rows:
        for i, c in enumerate(r):
            lens[i] = max(lens[i], min(len(norm(c.text())), 60))
    longest = [0] * n
    for r in rows:
        for i, c in enumerate(r):
            words = norm(c.text()).split() or [""]
            longest[i] = max(longest[i], max(len(w) for w in words))
    lens = [max(x, int(lw * 1.6) + 2, 6) for x, lw in zip(lens, longest)]
    s = sum(lens)
    return [int(total * x / s) for x in lens]


def table(node, ctx, size=9):
    rows = [[c for c in r.children if isinstance(c, Node) and c.tag in ("td", "th")]
            for r in node.find_all(lambda n: n.tag == "tr")]
    widths = col_widths(rows)
    border = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="C9CED6"/>'
    out = ['<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:jc w:val="center"/><w:tblBorders>'
           + "".join(border.format(s) for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
           + '</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="50" w:type="dxa"/>'
           '<w:left w:w="90" w:type="dxa"/><w:bottom w:w="50" w:type="dxa"/><w:right w:w="90" w:type="dxa"/>'
           '</w:tblCellMar></w:tblPr><w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + "</w:tblGrid>"]
    for ri, r in enumerate(rows):
        out.append("<w:tr><w:trPr><w:cantSplit/>" + ("<w:tblHeader/>" if ri == 0 else "") + "</w:trPr>")
        for ci, c in enumerate(r):
            shade = '<w:shd w:val="clear" w:color="auto" w:fill="EEF1F5"/>' if c.tag == "th" else ""
            jc = "right" if "num" in c.classes else "left"
            body = trim(inline(c, ctx, {"size": size, "bold": c.tag == "th"}))
            out.append(f'<w:tc><w:tcPr><w:tcW w:w="{widths[ci]}" w:type="dxa"/>{shade}</w:tcPr>'
                       + para(body, after=0, line=240, jc=jc) + "</w:tc>")
        out.append("</w:tr>")
    out.append("</w:tbl>")
    out.append(para("", after=60, jc=None))
    return "".join(out)


def flow_table(node, ctx):
    boxes = [b for b in node.children if isinstance(b, Node) and "box" in b.classes]
    w = 9360 // len(boxes)
    border = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="B9C0CA"/>'
    out = ['<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:jc w:val="center"/><w:tblBorders>'
           + "".join(border.format(s) for s in ("top", "left", "bottom", "right", "insideV"))
           + '</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="70" w:type="dxa"/>'
           '<w:left w:w="80" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/><w:right w:w="80" w:type="dxa"/>'
           '</w:tblCellMar></w:tblPr><w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}"/>' for _ in boxes)
           + "</w:tblGrid><w:tr><w:trPr><w:cantSplit/></w:trPr>"]
    for b in boxes:
        cell = []
        h4 = b.find(lambda n: n.tag == "h4")
        cell.append(para(run(norm(h4.text()).strip(), bold=True, size=8), after=60, line=240, jc="center"))
        rest = Node("div")
        rest.children = b.children[b.children.index(h4) + 1:]
        cur = ""
        for c in rest.children:
            if isinstance(c, Node) and c.tag == "ul":
                if cur.strip():
                    cell.append(para(trim(cur), after=0, line=240, jc="left"))
                    cur = ""
                for li in [x for x in c.children if isinstance(x, Node)]:
                    cell.append(para(run("• ", size=7.5) + trim(inline(li, ctx, {"size": 7.5})), after=0, line=240, jc="left"))
            else:
                holder = Node("span")
                holder.children = [c]
                cur += inline(holder, ctx, {"size": 7.5})
        if cur.strip():
            cell.append(para(trim(cur), after=0, line=240, jc="left"))
        out.append(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>' + "".join(cell) + "</w:tc>")
    out.append("</w:tr></w:tbl>")
    return "".join(out)


def png_size(data):
    w, h = struct.unpack(">II", data[16:24])
    return w, h


def image(path, ctx, width_in=6.4):
    data = path.read_bytes()
    name = f"tamperproof_{path.stem}.png"
    ctx.media.append((name, data))
    rid = ctx.rel(IMAGE, f"media/{name}")
    w, h = png_size(data)
    cx = int(width_in * EMU)
    cy = int(cx * h / w)
    ctx.pic_id += 1
    pid = ctx.pic_id
    drawing = (
        f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
        f'<wp:docPr id="{pid}" name="Figure {pid}"/><wp:cNvGraphicFramePr/>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
        f'<pic:nvPicPr><pic:cNvPr id="{pid}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        "</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>")
    return para(drawing, after=60, jc="center", keep_next=True)


class Converter:
    def __init__(self, ctx):
        self.ctx = ctx
        self.in_refs = False
        self.out = []

    def block(self, c, page_before=False):
        ctx, cls = self.ctx, c.classes
        if "newpage" in cls:
            self.out.append(page_break())
        if c.tag == "h2":
            self.out.append(heading(c.text(), 2))
        elif c.tag == "h3":
            self.out.append(heading(c.text(), 3))
        elif c.tag == "p":
            if "caption" in cls:
                self.out.append(para(trim(inline(c, ctx, {"size": 9, "italic": True})), after=160, line=240))
            elif "tcap" in cls:
                self.out.append(para(trim(inline(c, ctx, {"size": 9, "italic": True})), after=60, line=240, keep_next=True))
            elif self.in_refs:
                self.out.append(para(trim(inline(c, ctx, {"size": 9.5})), after=80, line=240,
                                     ind_left=432, hanging=432, jc="left"))
            else:
                self.out.append(para(trim(inline(c, ctx, {"size": BODY_PT}))))
        elif c.tag in ("ul", "ol"):
            if c.tag == "ol":
                num = ORDERED_NUMS[min(self.ctx.ol_used, len(ORDERED_NUMS) - 1)]
                self.ctx.ol_used += 1
            else:
                num = BULLET_NUM
            for li in [x for x in c.children if isinstance(x, Node) and x.tag == "li"]:
                self.out.append(para(trim(inline(li, ctx, {"size": BODY_PT})), num=num, after=60, ind_left=720, hanging=360))
        elif c.tag == "table":
            self.out.append(table(c, ctx))
        elif c.tag == "figure":
            img = c.find(lambda n: n.tag == "img")
            if img is not None:
                self.out.append(image((HERE / img.attrs["src"]).with_suffix(".png"), ctx))
            flow = c.find(lambda n: "flow" in n.classes)
            if flow is not None:
                self.out.append(flow_table(flow, ctx))
        elif "toc-box" in cls or "findings" in cls:
            for p in [x for x in c.children if isinstance(x, Node) and x.tag == "p"]:
                self.out.append(para(trim(inline(p, ctx, {"size": 10})), shade="EDF3FB",
                                     border_left=(24, "2370CD"), after=0, line=252, ind_left=144, ind_right=0, jc="left"))
            self.out.append(para("", after=60, jc=None))
        elif "prompt" in cls:
            self.out.append(para(trim(inline(c, ctx, {"size": 8, "mono": True}, preserve=True)),
                                 shade="F6F7F9", after=160, line=240, jc="left"))
        elif c.tag == "div":
            prev = self.in_refs
            self.in_refs = prev or "refs" in cls
            for cc in c.children:
                if isinstance(cc, Node):
                    self.block(cc)
            self.in_refs = prev


# ------------------------------------------------------------------ assembly
def set_text_runs(par_xml, new_texts):
    """Replace the w:t contents in order; extra w:t are emptied."""
    ts = list(re.finditer(r'(<w:t(?: [^>]*)?>)([^<]*)(</w:t>)', par_xml))
    out, last = [], 0
    for i, m in enumerate(ts):
        out.append(par_xml[last:m.start()])
        val = new_texts[i] if i < len(new_texts) else ""
        out.append(m.group(1) + escape(val) + m.group(3))
        last = m.end()
    out.append(par_xml[last:])
    return "".join(out)


def build(template: Path):
    tb = TreeBuilder()
    tb.feed(SRC.read_text(encoding="utf-8"))
    body = tb.root.find(lambda n: n.tag == "body")
    page1 = body.find(lambda n: "page1" in n.classes)

    zin = zipfile.ZipFile(template)
    files = {n: zin.read(n) for n in zin.namelist()}
    doc = files["word/document.xml"].decode("utf-8")
    rels = files["word/_rels/document.xml.rels"].decode("utf-8")
    ctx = Ctx(rels_start=100)

    # ---- front matter: title
    title = page1.find(lambda n: n.tag == "h1")
    title_plain = norm(" ".join(t if isinstance(t, str) else "" for t in title.children)).strip()
    doc = doc.replace(">PROJECT TITLE<", ">" + escape(title_plain) + "<", 1)

    # ---- authors: replace the template's narrow nested author table with a full-width 3-column table
    authors = [a for a in page1.find(lambda n: "authors" in n.classes).children if isinstance(a, Node)]
    cells = []
    col = 9360 // len(authors)
    for a in authors:
        name = a.find(lambda n: n.tag == "b").text().strip()
        lines, cur = [], ""
        for x in a.children:
            if isinstance(x, Node) and x.tag == "b":
                continue
            if isinstance(x, Node) and x.tag == "br":
                lines.append(cur); cur = ""
            else:
                cur += x if isinstance(x, str) else x.text()
        lines.append(cur)
        lines = [norm(l).strip() for l in lines if norm(l).strip()]
        cell_runs = run(name, bold=True, size=10.5)
        for line in lines:
            cell_runs += "<w:r><w:br/></w:r>" + run(line, size=9)
        cells.append(f'<w:tc><w:tcPr><w:tcW w:w="{col}" w:type="dxa"/><w:vAlign w:val="top"/></w:tcPr>'
                     + para(cell_runs, after=0, line=252, jc="center") + "</w:tc>")
    nil = '<w:{0} w:val="nil"/>'
    author_tbl = ('<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>'
                  + "".join(nil.format(x) for x in ("top", "left", "bottom", "right", "insideH", "insideV"))
                  + '</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="40" w:type="dxa"/>'
                  '<w:right w:w="40" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
                  + "".join(f'<w:gridCol w:w="{col}"/>' for _ in authors) + "</w:tblGrid><w:tr>" + "".join(cells) + "</w:tr></w:tbl>")
    k = doc.index('<w:tblStyle w:val="Table3"/>')
    t_start = doc.rfind("<w:tbl>", 0, k)
    t_end = doc.index("</w:tbl>", k) + len("</w:tbl>")
    doc = doc[:t_start] + author_tbl + doc[t_end:]
    # the enclosing table (Table2) is 7185 twips in the template; widen it to the full text width
    k = doc.index('<w:tblStyle w:val="Table2"/>')
    g_end = doc.index("</w:tblGrid>", doc.index("</w:tblGridChange>", k)) + len("</w:tblGrid>")
    seg = doc[k:g_end]
    seg = seg.replace('<w:tblW w:w="7185.0" w:type="dxa"/>', '<w:tblW w:w="9360.0" w:type="dxa"/>')
    seg = re.sub(r'<w:gridCol w:w="(2070|3120|1995)"/>', '<w:gridCol w:w="3120"/>', seg)
    doc = doc[:k] + seg + doc[g_end:]

    # ---- abstract: replace the guidance paragraph text, remove italics/underline
    abstract = page1.find(lambda n: "abstract" in n.classes).find(lambda n: n.tag == "p")
    a_text = norm(abstract.text()).strip()
    k = doc.index("Summarize your project")
    p_start = doc.rfind("<w:p ", 0, k)
    p_end = doc.index("</w:p>", k) + len("</w:p>")
    pxml = doc[p_start:p_end]
    pxml = set_text_runs(pxml, [a_text])
    pxml = re.sub(r'<w:i w:val="1"/>|<w:iCs w:val="1"/>|<w:u w:val="single"/>', "", pxml)
    doc = doc[:p_start] + pxml + doc[p_end:]

    # ---- remove guidance box, rebuild the body after the front matter
    k = doc.index("How to use this template")
    cut = doc.rfind("<w:tbl>", 0, k)
    sect = doc.index("<w:sectPr")
    conv = Converter(ctx)
    started = False
    for c in body.children:
        if not isinstance(c, Node) or "page1" in c.classes:
            continue
        started = True
        conv.block(c)
    doc = doc[:cut] + "".join(conv.out) + doc[sect:]
    if "xmlns:a=" not in doc[:3000]:
        doc = doc.replace("<w:document ", '<w:document xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" ', 1)
    if "xmlns:pic=" not in doc[:3000]:
        doc = doc.replace("<w:document ", '<w:document xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" ', 1)
    files["word/document.xml"] = doc.encode("utf-8")

    # ---- relationships, media, content types
    add = "".join(f'<Relationship Id="{rid}" Type="{kind}" Target="{escape(tgt)}"' + (' TargetMode="External"' if ext else "") + "/>"
                  for rid, kind, tgt, ext in ctx.rels)
    files["word/_rels/document.xml.rels"] = rels.replace("</Relationships>", add + "</Relationships>").encode("utf-8")
    for name, data in ctx.media:
        files[f"word/media/{name}"] = data
    ct = files["[Content_Types].xml"].decode("utf-8")
    if 'Extension="png"' not in ct:
        ct = ct.replace("<Default ", '<Default ContentType="image/png" Extension="png"/><Default ', 1)
    files["[Content_Types].xml"] = ct.encode("utf-8")

    # ---- footnote: add track, drop the template's pink highlight
    fn = files["word/footnotes.xml"].decode("utf-8")
    fn = fn.replace('<w:shd w:fill="f4cccc" w:val="clear"/>', "")
    fn = fn.replace(">, December 2026<", "> (Apart Research with SL5), December 2026. Track 1: Threat Intelligence.<", 1)
    files["word/footnotes.xml"] = fn.encode("utf-8")

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        order = ["[Content_Types].xml"] + [n for n in files if n != "[Content_Types].xml"]
        for n in order:
            info = zipfile.ZipInfo(n, date_time=(2026, 12, 6, 0, 0, 0))  # fixed time: reproducible builds
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, files[n])
    print("wrote", OUT)


if __name__ == "__main__":
    template = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "template" / "apart_submission_template.docx"
    build(template)
