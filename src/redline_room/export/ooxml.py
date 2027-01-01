"""OOXML WordprocessingML helpers — sole place for X1 elements (AC-9)."""

from __future__ import annotations

from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NSMAP = {"w": W_NS}


def qn(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def make_ins(text: str, *, rev_id: int, author: str, date: str) -> etree._Element:
    ins = etree.Element(qn("ins"), nsmap=NSMAP)
    ins.set(qn("id"), str(rev_id))
    ins.set(qn("author"), author)
    ins.set(qn("date"), date)
    r = etree.SubElement(ins, qn("r"))
    t = etree.SubElement(r, qn("t"))
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text
    return ins


def make_del(text: str, *, rev_id: int, author: str, date: str) -> etree._Element:
    dele = etree.Element(qn("del"), nsmap=NSMAP)
    dele.set(qn("id"), str(rev_id))
    dele.set(qn("author"), author)
    dele.set(qn("date"), date)
    r = etree.SubElement(dele, qn("r"))
    t = etree.SubElement(r, qn("delText"))
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text
    return dele


def make_comment_range_start(cid: int) -> etree._Element:
    el = etree.Element(qn("commentRangeStart"), nsmap=NSMAP)
    el.set(qn("id"), str(cid))
    return el


def make_comment_range_end(cid: int) -> etree._Element:
    el = etree.Element(qn("commentRangeEnd"), nsmap=NSMAP)
    el.set(qn("id"), str(cid))
    return el


def make_comment_reference(cid: int) -> etree._Element:
    r = etree.Element(qn("r"), nsmap=NSMAP)
    ref = etree.SubElement(r, qn("commentReference"))
    ref.set(qn("id"), str(cid))
    return r


def make_comments_xml(comments: list[dict]) -> bytes:
    """Build comments.xml part."""
    root = etree.Element(qn("comments"), nsmap=NSMAP)
    for c in comments:
        comment = etree.SubElement(root, qn("comment"))
        comment.set(qn("id"), str(c["id"]))
        comment.set(qn("author"), c.get("author", "RedlineRoom"))
        comment.set(qn("date"), c.get("date", "2026-10-20T00:00:00Z"))
        p = etree.SubElement(comment, qn("p"))
        r = etree.SubElement(p, qn("r"))
        t = etree.SubElement(r, qn("t"))
        t.text = c.get("body", "")
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
