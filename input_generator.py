from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from pydantic import BaseModel, Field

from resume import Resume, ResumeItem, ResumeSection
from resume_builder import ResumeTheme, build_from_json

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional dependency
    load_dotenv = None


SYSTEM_PROMPT = """
You convert LinkedIn-profile PDF content into structured, ATS-friendly IT resume data.
Return only data that is directly supported by the PDF.

Rules:
- Do not invent employers, schools, dates, links, skills, metrics, or certifications.
- If a field is missing or unclear, leave it as an empty string or an empty list.
- Rewrite descriptive profile text into concise resume bullets when supported by the PDF.
- Keep bullets achievement-oriented and relevant for modern IT resumes.
- Prioritize technical experience, systems, security, software, networking, projects, leadership, education, and certifications.
- Preserve visible names, organizations, titles, technologies, and dates as faithfully as possible.
- Use section titles that fit a modern technical resume, such as Experience, Projects, Technical Skills, Education, Leadership, Certifications.
- Use reverse-chronological ordering when dates are available.
- Keep the summary brief and professional.
""".strip()

USER_PROMPT_TEMPLATE = """
Analyze the attached LinkedIn profile PDF and extract a structured resume payload.

Target profile type:
- Modern ATS-friendly IT / cybersecurity / software resume

Formatting goals for the extracted content:
- concise summary
- concise bullets
- strong technical emphasis
- empty strings instead of guesses for missing contact fields
- no fabricated metrics
""".strip()


class ExtractedSkillCategory(BaseModel):
    name: str = ""
    values: list[str] = Field(default_factory=list)


class ExtractedResumeItem(BaseModel):
    title: str = ""
    organization: str = ""
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    bullets: list[str] = Field(default_factory=list)
    subtitle: str = ""
    tags: list[str] = Field(default_factory=list)
    note: str = ""


class ExtractedResumeSection(BaseModel):
    title: str = ""
    items: list[ExtractedResumeItem] = Field(default_factory=list)


class ExtractedResumePayload(BaseModel):
    name: str = ""
    headline: str = ""
    location: str = ""
    phone: str = ""
    email: str = ""
    linkedin: str = ""
    github: str = ""
    website: str = ""
    summary: str = ""
    skills: list[ExtractedSkillCategory] = Field(default_factory=list)
    sections: list[ExtractedResumeSection] = Field(default_factory=list)


@dataclass(slots=True)
class GenerationResult:
    source_pdf: Path
    staged_pdf: Path
    extraction_json: Path
    resume_json: Path
    resume_pdf: Path


def load_environment() -> None:
    if load_dotenv is not None:
        load_dotenv()


def find_pdf_files(input_dir: Path) -> list[Path]:
    if not input_dir.exists():
        raise FileNotFoundError(
            f"Input directory does not exist: {input_dir}. Create it and place your LinkedIn PDF inside it."
        )
    pdfs = sorted([path for path in input_dir.iterdir() if path.is_file() and path.suffix.lower() == ".pdf"])
    if not pdfs:
        raise FileNotFoundError(f"No PDF files were found in {input_dir}")
    return pdfs


def resolve_input_pdf(input_dir: Path, explicit_pdf: str | None = None) -> Path:
    pdfs = find_pdf_files(input_dir)
    if explicit_pdf:
        target = Path(explicit_pdf)
        if not target.is_absolute():
            target = input_dir / explicit_pdf
        if not target.exists():
            raise FileNotFoundError(f"Specified PDF was not found: {target}")
        if target.suffix.lower() != ".pdf":
            raise ValueError(f"Specified file is not a PDF: {target}")
        return target
    return pdfs[0]


def stage_source_pdf(source_pdf: Path, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    staged_pdf = output_dir / source_pdf.name
    if source_pdf.resolve() != staged_pdf.resolve():
        shutil.copy2(source_pdf, staged_pdf)
    return staged_pdf


def get_openai_client():
    load_environment()
    try:
        from openai import OpenAI
    except ImportError as exc:  # pragma: no cover - depends on local environment
        raise RuntimeError(
            "The OpenAI Python SDK is not installed. Run: pip install --upgrade openai"
        ) from exc
    return OpenAI()


def extract_resume_payload_from_pdf(pdf_path: Path, *, model: str) -> ExtractedResumePayload:
    client = get_openai_client()

    with pdf_path.open("rb") as f:
        uploaded_file = client.files.create(file=f, purpose="user_data")

    response = client.responses.parse(
        model=model,
        input=[
            {"role": "system", "content": [{"type": "input_text", "text": SYSTEM_PROMPT}]},
            {
                "role": "user",
                "content": [
                    {"type": "input_file", "file_id": uploaded_file.id},
                    {"type": "input_text", "text": USER_PROMPT_TEMPLATE},
                ],
            },
        ],
        text_format=ExtractedResumePayload,
    )

    payload = response.output_parsed
    if payload is None:
        raise RuntimeError(
            "The OpenAI API did not return a parsed structured payload. "
            "Check your API key, model name, and SDK version."
        )
    return payload


def payload_to_resume(payload: ExtractedResumePayload) -> Resume:
    resume = Resume(
        name=payload.name,
        headline=payload.headline,
        location=payload.location,
        phone=payload.phone,
        email=payload.email,
        linkedin=payload.linkedin,
        github=payload.github,
        website=payload.website,
        summary=payload.summary,
    )

    for skill_category in payload.skills:
        resume.add_skill_category(skill_category.name, skill_category.values)

    for section in payload.sections:
        if not section.title.strip():
            continue
        resume_section = ResumeSection(title=section.title)
        for item in section.items:
            if not item.title.strip():
                continue
            resume_section.add_item(
                ResumeItem(
                    title=item.title,
                    organization=item.organization,
                    location=item.location,
                    start_date=item.start_date,
                    end_date=item.end_date,
                    bullets=item.bullets,
                    subtitle=item.subtitle,
                    tags=item.tags,
                    note=item.note,
                )
            )
        if resume_section.items:
            resume.add_section(resume_section)

    return resume


def write_extraction_json(payload: ExtractedResumePayload, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
    return path


def generate_resume_files(
    resume: Resume,
    json_output: str | Path,
    pdf_output: str | Path,
    *,
    accent: str | None = None,
) -> tuple[Path, Path]:
    json_path = resume.save_json(json_output)
    pdf_path = Path(pdf_output)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    theme = ResumeTheme(accent_hex=accent) if accent else None
    build_from_json(json_path, pdf_path, theme=theme)
    return json_path, pdf_path


def generate_from_linkedin_pdf(
    *,
    input_dir: Path,
    output_dir: Path,
    pdf_name: str | None = None,
    model: str = "gpt-5",
    accent: str | None = None,
) -> GenerationResult:
    source_pdf = resolve_input_pdf(input_dir, explicit_pdf=pdf_name)
    staged_pdf = stage_source_pdf(source_pdf, output_dir)

    payload = extract_resume_payload_from_pdf(source_pdf, model=model)

    extraction_json = output_dir / f"{source_pdf.stem}_extracted.json"
    write_extraction_json(payload, extraction_json)

    resume = payload_to_resume(payload)

    resume_json = output_dir / f"{source_pdf.stem}_resume.json"
    resume_pdf = output_dir / f"{source_pdf.stem}_resume.pdf"
    generate_resume_files(resume, resume_json, resume_pdf, accent=accent)

    return GenerationResult(
        source_pdf=source_pdf,
        staged_pdf=staged_pdf,
        extraction_json=extraction_json,
        resume_json=resume_json,
        resume_pdf=resume_pdf,
    )


def _default_project_paths(script_path: Path) -> tuple[Path, Path]:
    root = script_path.resolve().parent
    return root / "input", root / "output"


def main() -> None:
    default_input_dir, default_output_dir = _default_project_paths(Path(__file__))

    parser = argparse.ArgumentParser(
        description=(
            "Scan the input folder for a LinkedIn profile PDF, extract a structured resume with the OpenAI API, "
            "save intermediate JSON into the output folder, and build the final PDF with resume_builder.py"
        )
    )
    parser.add_argument("--input-dir", default=str(default_input_dir), help="Folder that contains LinkedIn profile PDFs")
    parser.add_argument("--output-dir", default=str(default_output_dir), help="Folder for staged PDFs, JSON, and final PDF")
    parser.add_argument("--pdf", help="Optional specific PDF filename inside the input directory")
    parser.add_argument("--model", default="gpt-5", help="OpenAI model name to use for extraction")
    parser.add_argument("--accent", help="Optional accent color like #1F3A5F")
    args = parser.parse_args()

    result = generate_from_linkedin_pdf(
        input_dir=Path(args.input_dir),
        output_dir=Path(args.output_dir),
        pdf_name=args.pdf,
        model=args.model,
        accent=args.accent,
    )

    print(f"Source PDF:       {result.source_pdf}")
    print(f"Staged PDF:       {result.staged_pdf}")
    print(f"Extraction JSON:  {result.extraction_json}")
    print(f"Resume JSON:      {result.resume_json}")
    print(f"Resume PDF:       {result.resume_pdf}")


if __name__ == "__main__":
    main()
