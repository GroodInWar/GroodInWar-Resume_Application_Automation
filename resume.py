from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ResumeSerializationError(ValueError):
    """Raised when resume data cannot be serialized into the expected schema."""


def _clean_string(value: Any, field_name: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be a string, got {type(value).__name__}")
    return value.strip()


def _clean_str_list(values: Any, field_name: str) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise TypeError(f"{field_name} must be a list[str], got {type(values).__name__}")
    cleaned: list[str] = []
    for index, value in enumerate(values):
        if not isinstance(value, str):
            raise TypeError(f"{field_name}[{index}] must be a string, got {type(value).__name__}")
        stripped = value.strip()
        if stripped:
            cleaned.append(stripped)
    return cleaned


def _clean_skills(skills: Any) -> dict[str, list[str]]:
    if skills is None:
        return {}
    if not isinstance(skills, dict):
        raise TypeError(f"skills must be a dict[str, list[str]], got {type(skills).__name__}")

    cleaned: dict[str, list[str]] = {}
    for key, value in skills.items():
        if not isinstance(key, str):
            raise TypeError("All skill category names must be strings")
        category = key.strip()
        if not category:
            continue
        if isinstance(value, str):
            entries = [value]
        else:
            entries = _clean_str_list(value, f"skills['{category}']")
        if entries:
            cleaned[category] = entries
    return cleaned


@dataclass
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

    def __post_init__(self) -> None:
        self.title = _clean_string(self.title, "title")
        self.organization = _clean_string(self.organization, "organization")
        self.location = _clean_string(self.location, "location")
        self.start_date = _clean_string(self.start_date, "start_date")
        self.end_date = _clean_string(self.end_date, "end_date")
        self.subtitle = _clean_string(self.subtitle, "subtitle")
        self.note = _clean_string(self.note, "note")
        self.bullets = _clean_str_list(self.bullets, "bullets")
        self.tags = _clean_str_list(self.tags, "tags")

        if not self.title:
            raise ResumeSerializationError("ResumeItem requires a non-empty title")

    def add_bullet(self, bullet: str) -> "ResumeItem":
        clean_bullet = _clean_string(bullet, "bullet")
        if clean_bullet:
            self.bullets.append(clean_bullet)
        return self

    def add_tag(self, tag: str) -> "ResumeItem":
        clean_tag = _clean_string(tag, "tag")
        if clean_tag:
            self.tags.append(clean_tag)
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "organization": self.organization,
            "location": self.location,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "bullets": list(self.bullets),
            "subtitle": self.subtitle,
            "tags": list(self.tags),
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ResumeItem":
        if not isinstance(data, dict):
            raise TypeError(f"ResumeItem.from_dict expected dict, got {type(data).__name__}")
        return cls(
            title=data.get("title", ""),
            organization=data.get("organization", ""),
            location=data.get("location", ""),
            start_date=data.get("start_date", ""),
            end_date=data.get("end_date", ""),
            bullets=data.get("bullets", []),
            subtitle=data.get("subtitle", ""),
            tags=data.get("tags", []),
            note=data.get("note", ""),
        )


@dataclass
class ResumeSection:
    title: str
    items: list[ResumeItem] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.title = _clean_string(self.title, "title")
        if not self.title:
            raise ResumeSerializationError("ResumeSection requires a non-empty title")
        normalized_items: list[ResumeItem] = []
        for item in self.items:
            if not isinstance(item, ResumeItem):
                raise TypeError("ResumeSection.items must contain ResumeItem objects")
            normalized_items.append(item)
        self.items = normalized_items

    def add_item(self, item: ResumeItem) -> "ResumeSection":
        if not isinstance(item, ResumeItem):
            raise TypeError("add_item expects a ResumeItem")
        self.items.append(item)
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "items": [item.to_dict() for item in self.items],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ResumeSection":
        if not isinstance(data, dict):
            raise TypeError(f"ResumeSection.from_dict expected dict, got {type(data).__name__}")
        items_in = data.get("items", []) or []
        if not isinstance(items_in, list):
            raise TypeError("section 'items' must be a list")
        items = [ResumeItem.from_dict(item) for item in items_in]
        return cls(title=data.get("title", ""), items=items)


@dataclass
class Resume:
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

    def __post_init__(self) -> None:
        self.name = _clean_string(self.name, "name")
        self.headline = _clean_string(self.headline, "headline")
        self.location = _clean_string(self.location, "location")
        self.phone = _clean_string(self.phone, "phone")
        self.email = _clean_string(self.email, "email")
        self.linkedin = _clean_string(self.linkedin, "linkedin")
        self.github = _clean_string(self.github, "github")
        self.website = _clean_string(self.website, "website")
        self.summary = _clean_string(self.summary, "summary")
        self.skills = _clean_skills(self.skills)

        normalized_sections: list[ResumeSection] = []
        for section in self.sections:
            if not isinstance(section, ResumeSection):
                raise TypeError("Resume.sections must contain ResumeSection objects")
            normalized_sections.append(section)
        self.sections = normalized_sections

        if not self.name:
            raise ResumeSerializationError("Resume requires a non-empty name")

    def add_skill_category(self, category: str, values: list[str]) -> "Resume":
        clean_category = _clean_string(category, "category")
        clean_values = _clean_str_list(values, f"skills['{clean_category}']")
        if clean_category and clean_values:
            self.skills[clean_category] = clean_values
        return self

    def add_section(self, section: ResumeSection) -> "Resume":
        if not isinstance(section, ResumeSection):
            raise TypeError("add_section expects a ResumeSection")
        self.sections.append(section)
        return self

    def get_or_create_section(self, title: str) -> ResumeSection:
        clean_title = _clean_string(title, "section title")
        if not clean_title:
            raise ResumeSerializationError("Section title cannot be empty")
        for section in self.sections:
            if section.title.lower() == clean_title.lower():
                return section
        section = ResumeSection(title=clean_title)
        self.sections.append(section)
        return section

    def add_section_item(self, section_title: str, item: ResumeItem) -> "Resume":
        section = self.get_or_create_section(section_title)
        section.add_item(item)
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "headline": self.headline,
            "location": self.location,
            "phone": self.phone,
            "email": self.email,
            "linkedin": self.linkedin,
            "github": self.github,
            "website": self.website,
            "summary": self.summary,
            "skills": {category: list(values) for category, values in self.skills.items()},
            "sections": [section.to_dict() for section in self.sections],
        }

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def save_json(self, path: str | Path, *, indent: int = 2) -> Path:
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(self.to_json(indent=indent), encoding="utf-8")
        return output_path

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Resume":
        if not isinstance(data, dict):
            raise TypeError(f"Resume.from_dict expected dict, got {type(data).__name__}")
        sections_in = data.get("sections", []) or []
        if not isinstance(sections_in, list):
            raise TypeError("sections must be a list")
        sections = [ResumeSection.from_dict(section) for section in sections_in]
        return cls(
            name=data.get("name", ""),
            headline=data.get("headline", ""),
            location=data.get("location", ""),
            phone=data.get("phone", ""),
            email=data.get("email", ""),
            linkedin=data.get("linkedin", ""),
            github=data.get("github", ""),
            website=data.get("website", ""),
            summary=data.get("summary", ""),
            skills=data.get("skills", {}),
            sections=sections,
        )

    @classmethod
    def from_json(cls, json_text: str) -> "Resume":
        return cls.from_dict(json.loads(json_text))

    @classmethod
    def load_json(cls, path: str | Path) -> "Resume":
        input_path = Path(path)
        return cls.from_json(input_path.read_text(encoding="utf-8"))
