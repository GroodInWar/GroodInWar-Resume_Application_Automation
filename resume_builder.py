from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, StyleSheet1, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)


# =========================
# Data model
# =========================

@dataclass(slots=True)
class ResumeTheme:
    page_size: tuple[float, float] = LETTER
    left_margin: float = 0.72 * inch
    right_margin: float = 0.72 * inch
    top_margin: float = 0.72 * inch
    bottom_margin: float = 0.58 * inch
    accent_hex: str = "#1F3A5F"
    secondary_hex: str = "#5B7083"
    rule_hex: str = "#C8D2DC"
    body_font: str = "Helvetica"
    bold_font: str = "Helvetica-Bold"
    name_size: float = 18
    body_size: float = 9.6
    bullet_size: float = 9.3
    section_title_size: float = 10.2
    meta_size: float = 8.8
    line_height: float = 12.2
    bullet_indent: float = 12
    bullet_gap: float = 3.2
    section_gap: float = 8
    item_gap: float = 5
    header_gap: float = 8
    show_page_numbers: bool = True
    page_header_name: bool = True


@dataclass(slots=True)
class ResumeItem:
    title: str
    organization: str = ""
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    bullets: list[str] = field(default_factory=list)
    subtitle: str = ""
    tags: list[str] = field(default_factory=list)
    note: str = ""


@dataclass(slots=True)
class ResumeSection:
    title: str
    items: list[ResumeItem] = field(default_factory=list)


@dataclass(slots=True)
class ResumeData:
    name: str
    headline: str = ""
    location: str = ""
    phone: str = ""
    email: str = ""
    linkedin: str = ""
    github: str = ""
    website: str = ""
    summary: str = ""
    skills: dict[str, list[str]] = field(default_factory=dict)
    sections: list[ResumeSection] = field(default_factory=list)


# =========================
# Parsing / validation
# =========================


def _to_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]



def _require_string(data: dict[str, Any], key: str, default: str = "") -> str:
    value = data.get(key, default)
    if value is None:
        return default
    if not isinstance(value, str):
        raise TypeError(f"Expected '{key}' to be a string, got {type(value).__name__}")
    return value.strip()



def parse_resume_data(raw: dict[str, Any]) -> ResumeData:
    name = _require_string(raw, "name")
    if not name:
        raise ValueError("'name' is required")

    skills_in = raw.get("skills", {}) or {}
    if not isinstance(skills_in, dict):
        raise TypeError("'skills' must be an object mapping category -> list[str]")
    skills: dict[str, list[str]] = {}
    for category, values in skills_in.items():
        if not isinstance(category, str):
            raise TypeError("Skill category names must be strings")
        skills[category.strip()] = [str(v).strip() for v in _to_list(values) if str(v).strip()]

    sections_in = raw.get("sections", []) or []
    if not isinstance(sections_in, list):
        raise TypeError("'sections' must be a list")

    sections: list[ResumeSection] = []
    for section in sections_in:
        if not isinstance(section, dict):
            raise TypeError("Each section must be an object")
        title = _require_string(section, "title")
        if not title:
            raise ValueError("Each section needs a title")
        items_in = section.get("items", []) or []
        if not isinstance(items_in, list):
            raise TypeError(f"Section '{title}' items must be a list")
        items: list[ResumeItem] = []
        for item in items_in:
            if not isinstance(item, dict):
                raise TypeError(f"Items in section '{title}' must be objects")
            bullets = [str(b).strip() for b in _to_list(item.get("bullets", [])) if str(b).strip()]
            tags = [str(t).strip() for t in _to_list(item.get("tags", [])) if str(t).strip()]
            items.append(
                ResumeItem(
                    title=_require_string(item, "title"),
                    organization=_require_string(item, "organization"),
                    location=_require_string(item, "location"),
                    start_date=_require_string(item, "start_date"),
                    end_date=_require_string(item, "end_date"),
                    bullets=bullets,
                    subtitle=_require_string(item, "subtitle"),
                    tags=tags,
                    note=_require_string(item, "note"),
                )
            )
        sections.append(ResumeSection(title=title, items=items))

    return ResumeData(
        name=name,
        headline=_require_string(raw, "headline"),
        location=_require_string(raw, "location"),
        phone=_require_string(raw, "phone"),
        email=_require_string(raw, "email"),
        linkedin=_require_string(raw, "linkedin"),
        github=_require_string(raw, "github"),
        website=_require_string(raw, "website"),
        summary=_require_string(raw, "summary"),
        skills=skills,
        sections=sections,
    )


# =========================
# Styles
# =========================


def build_styles(theme: ResumeTheme) -> StyleSheet1:
    base = getSampleStyleSheet()
    styles = StyleSheet1()
    accent = colors.HexColor(theme.accent_hex)
    secondary = colors.HexColor(theme.secondary_hex)

    styles.add(
        ParagraphStyle(
            name="Name",
            parent=base["Title"],
            fontName=theme.bold_font,
            fontSize=theme.name_size,
            leading=theme.name_size + 2,
            alignment=TA_CENTER,
            textColor=accent,
            spaceAfter=2,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Headline",
            parent=base["BodyText"],
            fontName=theme.body_font,
            fontSize=theme.body_size,
            leading=theme.body_size + 2,
            alignment=TA_CENTER,
            textColor=secondary,
            spaceAfter=2,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Contact",
            parent=base["BodyText"],
            fontName=theme.body_font,
            fontSize=theme.meta_size,
            leading=theme.meta_size + 2,
            alignment=TA_CENTER,
            textColor=colors.black,
            spaceAfter=theme.header_gap,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionTitle",
            parent=base["Heading2"],
            fontName=theme.bold_font,
            fontSize=theme.section_title_size,
            leading=theme.section_title_size + 2,
            textColor=accent,
            spaceBefore=2,
            spaceAfter=2,
            allCaps=True,
            tracking=0.4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body",
            parent=base["BodyText"],
            fontName=theme.body_font,
            fontSize=theme.body_size,
            leading=theme.line_height,
            alignment=TA_JUSTIFY,
            textColor=colors.black,
            spaceAfter=2,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ItemTitle",
            parent=base["BodyText"],
            fontName=theme.bold_font,
            fontSize=theme.body_size,
            leading=theme.line_height,
            textColor=colors.black,
            spaceAfter=0,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ItemMeta",
            parent=base["BodyText"],
            fontName=theme.body_font,
            fontSize=theme.meta_size,
            leading=theme.meta_size + 2,
            textColor=secondary,
            spaceAfter=0,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Bullet",
            parent=base["BodyText"],
            fontName=theme.body_font,
            fontSize=theme.bullet_size,
            leading=theme.line_height,
            leftIndent=theme.bullet_indent,
            firstLineIndent=0,
            bulletIndent=0,
            spaceAfter=theme.bullet_gap,
            textColor=colors.black,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SkillLine",
            parent=base["BodyText"],
            fontName=theme.body_font,
            fontSize=theme.body_size,
            leading=theme.line_height,
            textColor=colors.black,
            spaceAfter=2,
        )
    )
    return styles


# =========================
# Helpers
# =========================


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )



def _link(url: str, label: str | None = None) -> str:
    safe_url = _escape(url)
    safe_label = _escape(label or url)
    return f'<link href="{safe_url}" color="blue">{safe_label}</link>'



def _join_nonempty(parts: Iterable[str], sep: str = " · ") -> str:
    return sep.join([p.strip() for p in parts if p and p.strip()])



def _date_range(item: ResumeItem) -> str:
    if item.start_date and item.end_date:
        return f"{item.start_date} - {item.end_date}"
    return item.start_date or item.end_date


# =========================
# Story builders
# =========================


def build_header(story: list[Any], data: ResumeData, styles: StyleSheet1, theme: ResumeTheme) -> None:
    story.append(Paragraph(_escape(data.name), styles["Name"]))

    if data.headline:
        story.append(Paragraph(_escape(data.headline), styles["Headline"]))

    contact_parts: list[str] = []
    if data.location:
        contact_parts.append(_escape(data.location))
    if data.phone:
        contact_parts.append(_escape(data.phone))
    if data.email:
        contact_parts.append(_link(f"mailto:{data.email}", data.email))
    if data.linkedin:
        contact_parts.append(_link(data.linkedin, "LinkedIn"))
    if data.github:
        contact_parts.append(_link(data.github, "GitHub"))
    if data.website:
        contact_parts.append(_link(data.website, "Portfolio"))

    if contact_parts:
        story.append(Paragraph(" &nbsp;|&nbsp; ".join(contact_parts), styles["Contact"]))

    story.append(
        HRFlowable(
            width="100%",
            thickness=0.8,
            lineCap="round",
            color=colors.HexColor(theme.rule_hex),
            spaceBefore=0,
            spaceAfter=theme.section_gap,
        )
    )



def build_summary(story: list[Any], data: ResumeData, styles: StyleSheet1) -> None:
    if not data.summary:
        return
    story.append(Paragraph("Summary", styles["SectionTitle"]))
    story.append(Paragraph(_escape(data.summary), styles["Body"]))
    story.append(Spacer(1, 4))



def build_skills(story: list[Any], data: ResumeData, styles: StyleSheet1) -> None:
    if not data.skills:
        return
    story.append(Paragraph("Technical Skills", styles["SectionTitle"]))
    for category, values in data.skills.items():
        if not values:
            continue
        category_markup = f"<b>{_escape(category)}:</b>"
        line_markup = f"{category_markup} {_escape(', '.join(values))}"
        story.append(Paragraph(line_markup, styles["SkillLine"]))
    story.append(Spacer(1, 4))



def _build_item_block(item: ResumeItem, styles: StyleSheet1) -> list[Any]:
    block: list[Any] = []

    left_line = _escape(item.title)
    if item.organization:
        left_line += f" | {_escape(item.organization)}"

    right_meta = _join_nonempty([_date_range(item), item.location])

    block.append(Paragraph(f"<b>{left_line}</b>", styles["ItemTitle"]))
    if item.subtitle or right_meta or item.tags:
        meta_parts: list[str] = []
        if item.subtitle:
            meta_parts.append(_escape(item.subtitle))
        if item.tags:
            meta_parts.append(_escape(" | ".join(item.tags)))
        if right_meta:
            meta_parts.append(_escape(right_meta))
        block.append(Paragraph(_join_nonempty(meta_parts), styles["ItemMeta"]))
    if item.note:
        block.append(Paragraph(_escape(item.note), styles["Body"]))
    for bullet in item.bullets:
        block.append(Paragraph(_escape(bullet), styles["Bullet"], bulletText="•"))
    block.append(Spacer(1, 2))
    return block



def build_sections(story: list[Any], data: ResumeData, styles: StyleSheet1, theme: ResumeTheme) -> None:
    for section in data.sections:
        if not section.items:
            continue
        story.append(Paragraph(_escape(section.title), styles["SectionTitle"]))
        story.append(
            HRFlowable(
                width="100%",
                thickness=0.55,
                lineCap="round",
                color=colors.HexColor(theme.rule_hex),
                spaceBefore=0,
                spaceAfter=4,
            )
        )
        for item in section.items:
            story.extend(_build_item_block(item, styles))
        story.append(Spacer(1, theme.item_gap))


# =========================
# PDF build
# =========================


def _draw_page_chrome(canvas, doc, data: ResumeData, theme: ResumeTheme) -> None:
    canvas.saveState()

    if theme.page_header_name and canvas.getPageNumber() > 1:
        canvas.setFont(theme.body_font, 8.4)
        canvas.setFillColor(colors.HexColor(theme.secondary_hex))
        canvas.drawString(doc.leftMargin, LETTER[1] - 0.42 * inch, data.name)

    if theme.show_page_numbers and canvas.getPageNumber() > 1:
        canvas.setFont(theme.body_font, 8.4)
        canvas.setFillColor(colors.HexColor(theme.secondary_hex))
        canvas.drawRightString(
            LETTER[0] - doc.rightMargin,
            0.36 * inch,
            f"Page {canvas.getPageNumber()}"
        )

    canvas.restoreState()



def build_resume_pdf(data: ResumeData, output_path: str | Path, theme: ResumeTheme | None = None) -> Path:
    theme = theme or ResumeTheme()
    styles = build_styles(theme)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output),
        pagesize=theme.page_size,
        leftMargin=theme.left_margin,
        rightMargin=theme.right_margin,
        topMargin=theme.top_margin,
        bottomMargin=theme.bottom_margin,
        title=f"Resume - {data.name}",
        author=data.name,
        subject="ATS-friendly resume",
    )

    story: list[Any] = []
    build_header(story, data, styles, theme)
    build_summary(story, data, styles)
    build_skills(story, data, styles)
    build_sections(story, data, styles, theme)

    # Light KeepTogether use: keeps short intro blocks clean without risking giant whitespace.
    compact_story: list[Any] = []
    i = 0
    while i < len(story):
        element = story[i]
        if isinstance(element, Paragraph) and getattr(element.style, "name", "") == "SectionTitle":
            group = [element]
            j = i + 1
            while j < len(story) and len(group) < 3:
                group.append(story[j])
                if isinstance(story[j], Spacer):
                    j += 1
                    break
                j += 1
            compact_story.append(KeepTogether(group))
            i = j
        else:
            compact_story.append(element)
            i += 1

    on_page = lambda canvas, doc: _draw_page_chrome(canvas, doc, data, theme)
    doc.build(compact_story, onFirstPage=on_page, onLaterPages=on_page)
    return output


# =========================
# JSON I/O / CLI
# =========================


def load_resume_json(path: str | Path) -> ResumeData:
    with open(path, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    return parse_resume_data(raw)



def build_from_json(input_path: str | Path, output_path: str | Path, theme: ResumeTheme | None = None) -> Path:
    data = load_resume_json(input_path)
    return build_resume_pdf(data, output_path, theme=theme)



def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a modular ATS-friendly resume PDF from structured JSON using ReportLab."
    )
    parser.add_argument("--input", required=True, help="Path to resume JSON input")
    parser.add_argument("--output", required=True, help="Path to output PDF")
    parser.add_argument("--accent", help="Optional accent color like #1F3A5F")
    args = parser.parse_args()

    theme = ResumeTheme(accent_hex=args.accent) if args.accent else ResumeTheme()
    build_from_json(args.input, args.output, theme=theme)


if __name__ == "__main__":
    main()
