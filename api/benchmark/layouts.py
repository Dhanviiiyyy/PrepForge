# api/benchmark/layouts.py
"""Renders a synthetic Person to PDF in one of four common resume layouts."""

from __future__ import annotations

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Frame, ListFlowable, ListItem, PageTemplate, BaseDocTemplate, Paragraph,
    SimpleDocTemplate, Spacer, Table, TableStyle, FrameBreak,
)

from benchmark.synth import Person

_base = getSampleStyleSheet()
NAME = ParagraphStyle("name", parent=_base["Title"], fontSize=18, spaceAfter=2)
H = ParagraphStyle("h", parent=_base["Heading2"], fontSize=11.5, spaceBefore=6, spaceAfter=2,
                   textColor=colors.HexColor("#1f3b57"))
BODY = ParagraphStyle("body", parent=_base["BodyText"], fontSize=9.5, leading=12)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8.5, leading=10.5)


def _bullets(items, style=BODY):
    return ListFlowable([ListItem(Paragraph(t, style), leftIndent=10) for t in items],
                        bulletType="bullet", start="•", leftIndent=10)


def _edu_lines(p: Person):
    return [f"<b>{e['degree']}</b>, {e['institution']} ({e['year']}) — "
            f"{'CGPA' if '%' not in e['cgpa'] else 'Score'}: {e['cgpa']}" for e in p.education]


def _project_block(p: Person, style=BODY):
    out = []
    for pr in p.projects:
        out.append(Paragraph(f"<b>{pr['title']}</b> | <i>{', '.join(pr['technologies'])}</i>", style))
        out.append(_bullets([pr["description"]], style))
    return out


def _exp_block(p: Person, style=BODY):
    out = []
    for e in p.experience:
        out.append(Paragraph(f"<b>{e['role']}</b>, {e['company']} ({e['duration']})", style))
        out.append(_bullets([e["description"]], style))
    return out


def _por_lines(p: Person):
    return [f"{x['role']}, {x['organization']} ({x['duration']})" for x in p.positions]


def _sections(p: Person, style=BODY, include=("education", "skills", "projects", "experience", "positions")):
    h = p.headings
    story = []
    if "education" in include:
        story += [Paragraph(h["education"], H), _bullets(_edu_lines(p), style)]
    if "skills" in include:
        story += [Paragraph(h["skills"], H), Paragraph(", ".join(p.skills), style)]
    if "projects" in include:
        story += [Paragraph(h["projects"], H), *_project_block(p, style)]
    if "experience" in include and p.experience:
        story += [Paragraph(h["experience"], H), *_exp_block(p, style)]
    if "positions" in include and p.positions:
        story += [Paragraph(h["positions"], H), _bullets(_por_lines(p), style)]
    return story


def render_classic(p: Person, path: str) -> None:
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm)
    story = [Paragraph(p.name, NAME),
             Paragraph(f"{p.email} &nbsp;|&nbsp; {p.phone}", BODY), Spacer(1, 4)]
    doc.build(story + _sections(p))


def render_compact(p: Person, path: str) -> None:
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=10 * mm, bottomMargin=10 * mm)
    head = Table([[Paragraph(f"<b>{p.name}</b>", NAME),
                   Paragraph(f"{p.email}<br/>{p.phone}", SMALL)]], colWidths=[110 * mm, 70 * mm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story = [head, Spacer(1, 2)] + _sections(p, SMALL)
    doc.build(story)


def render_table(p: Person, path: str) -> None:
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm)
    rows = [["Degree", "Institution", "Year", "CGPA / %"]] + [
        [Paragraph(e["degree"], SMALL), Paragraph(e["institution"], SMALL), e["year"], e["cgpa"]]
        for e in p.education]
    t = Table(rows, colWidths=[52 * mm, 70 * mm, 28 * mm, 26 * mm])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
    ]))
    story = [Paragraph(p.name, NAME), Paragraph(f"Email: {p.email} &nbsp; Phone: {p.phone}", BODY),
             Paragraph(p.headings["education"], H), t]
    story += _sections(p, include=("skills", "projects", "experience", "positions"))
    doc.build(story)


def render_two_column(p: Person, path: str) -> None:
    """Sidebar (contact, skills, education) beside the main column. Text order
    in the PDF follows the frames, which is a common source of parsing errors."""
    w, hgt = A4
    margin = 12 * mm
    side_w = 58 * mm
    gap = 6 * mm
    side = Frame(margin, margin, side_w, hgt - 2 * margin, id="side", showBoundary=0)
    main = Frame(margin + side_w + gap, margin, w - 2 * margin - side_w - gap,
                 hgt - 2 * margin, id="main", showBoundary=0)
    later = Frame(margin, margin, w - 2 * margin, hgt - 2 * margin, id="later")
    doc = BaseDocTemplate(path, pagesize=A4)
    doc.addPageTemplates([PageTemplate(id="first", frames=[side, main], autoNextPageTemplate="rest"),
                          PageTemplate(id="rest", frames=[later])])
    sidebar = [Paragraph(p.name, ParagraphStyle("n2", parent=NAME, fontSize=15)),
               Paragraph(p.email, SMALL), Paragraph(p.phone, SMALL),
               Paragraph(p.headings["skills"], H), _bullets(p.skills, SMALL),
               Paragraph(p.headings["education"], H), _bullets(_edu_lines(p), SMALL)]
    story = sidebar + [FrameBreak()] + _sections(p, include=("projects", "experience", "positions"))
    doc.build(story)


RENDERERS = {
    "classic": render_classic,
    "two_column": render_two_column,
    "compact": render_compact,
    "table": render_table,
}


def render(p: Person, path: str) -> None:
    RENDERERS[p.layout](p, path)
