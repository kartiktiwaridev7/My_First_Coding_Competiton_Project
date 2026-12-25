import io
import json
import os
import re
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

import httpx
from pypdf import PdfReader
from docx import Document

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB

class ResumeValidationError(ValueError):
    """Raised when an uploaded file is not a valid PDF or DOCX resume."""
    pass


# Curated skill catalog: (canonical display label, regex pattern)
SKILL_PATTERNS: List[Tuple[str, str]] = [
    ("Python", r"\bpython\b"),
    ("JavaScript", r"\b(?:javascript|js|es6\+?)\b"),
    ("TypeScript", r"\btypescript\b"),
    ("HTML5", r"\bhtml5?\b"),
    ("CSS3", r"\bcss3?\b"),
    ("React", r"\breact(?:\.?js)?\b"),
    ("Next.js", r"\bnext\.?js\b"),
    ("Node.js", r"\bnode\.?js\b"),
    ("Express.js", r"\bexpress(?:\.?js)?\b"),
    ("Tailwind CSS", r"\btailwind(?:\s*css)?\b"),
    ("Bootstrap", r"\bbootstrap\b"),
    ("FastAPI", r"\bfastapi\b"),
    ("Django", r"\bdjango\b"),
    ("Flask", r"\bflask\b"),
    ("SQL", r"\bsql\b"),
    ("PostgreSQL", r"\bpostgres(?:ql)?\b"),
    ("MySQL", r"\bmysql\b"),
    ("SQLite", r"\bsqlite3?\b"),
    ("SQLAlchemy", r"\bsqlalchemy\b"),
    ("MongoDB", r"\bmongodb\b"),
    ("Machine Learning", r"\bmachine\s+learning\b"),
    ("Deep Learning", r"\bdeep\s+learning\b"),
    ("Data Analytics", r"\bdata\s+analytics?\b"),
    ("Data Science", r"\bdata\s+science\b"),
    ("NumPy", r"\bnumpy\b"),
    ("Pandas", r"\bpandas\b"),
    ("Scikit-learn", r"\bscikit[\s-]*learn\b|\bsklearn\b"),
    ("Matplotlib", r"\bmatplotlib\b"),
    ("Seaborn", r"\bseaborn\b"),
    ("Plotly", r"\bplotly\b"),
    ("TensorFlow", r"\btensorflow\b"),
    ("PyTorch", r"\bpytorch\b"),
    ("Keras", r"\bkeras\b"),
    ("OpenCV", r"\bopencv\b"),
    ("YOLO", r"\byolo(?:v\d+)?\b"),
    ("Computer Vision", r"\bcomputer\s+vision\b"),
    ("NLP", r"\bnlp\b|\bnatural\s+language\s+processing\b"),
    ("Generative AI", r"\bgenerative\s+ai\b|\bgen\s*ai\b"),
    ("Agentic AI", r"\bagentic\s+ai\b|\bai\s+agents?\b"),
    ("LLMs", r"\bllms?\b|\blarge\s+language\s+models?\b"),
    ("LangChain", r"\blangchain\b"),
    ("Power BI", r"\bpower\s*bi\b"),
    ("Tableau", r"\btableau\b"),
    ("Excel", r"\b(?:ms\s*)?excel\b"),
    ("Git", r"\bgit\b"),
    ("GitHub", r"\bgithub\b"),
    ("Docker", r"\bdocker\b"),
    ("Kubernetes", r"\bkubernetes\b|\bk8s\b"),
    ("AWS", r"\baws\b|\bamazon\s+web\s+services\b"),
    ("Azure", r"\bazure\b"),
    ("Google Cloud", r"\bgoogle\s+cloud\b|\bgcp\b"),
    ("Linux", r"\blinux\b"),
    ("C++", r"(?<![\w.])c\+\+(?![\w.])"),
    ("C#", r"(?<![\w.])c#(?![\w.])"),
    ("Java", r"\bjava\b"),
    ("Go", r"\bgolang\b"),
    ("Rust", r"\brust\b"),
    ("Flutter", r"\bflutter\b"),
    ("React Native", r"\breact\s+native\b"),
    ("REST APIs", r"\brest(?:ful)?\s*apis?\b"),
    ("GraphQL", r"\bgraphql\b"),
    ("Figma", r"\bfigma\b"),
    ("UI/UX", r"\bui\s*/\s*ux\b|\bux\s+design\b"),
    ("Cyber Security", r"\bcyber\s*security\b|\bethical\s+hacking\b"),
    ("Blockchain", r"\bblockchain\b|\bsolidity\b|\bweb3\b"),
    ("n8n", r"\bn8n\b"),
    ("Make", r"\bmake\.com\b"),
    ("Pygame", r"\bpygame\b"),
    ("Data Structures & Algorithms", r"\bdsa\b|\bdata\s+structures\b"),
]

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

NON_NAME_WORDS = {
    "resume", "curriculum", "vitae", "cv", "profile", "summary", "objective",
    "experience", "education", "skills", "projects", "certifications",
    "contact", "phone", "mobile", "email", "address", "github", "linkedin",
    "portfolio", "developer", "engineer", "student", "intern", "analyst",
    "india", "delhi", "noida", "ghaziabad", "gurugram", "bengaluru", "mumbai",
}


def validate_resume_file(filename: str, content: bytes) -> str:
    """Strictly allows only real PDF (.pdf) and Word (.docx) files."""
    if not filename:
        raise ResumeValidationError("No file selected. Please upload a PDF or Word (.docx) resume.")

    ext = os.path.splitext(filename.strip().lower())[1]
    if ext == ".doc":
        raise ResumeValidationError(
            "Legacy .doc format is not supported. Please save your Word resume as .docx or .pdf."
        )
    if ext not in (".pdf", ".docx"):
        raise ResumeValidationError(
            f"Unsupported file format '{ext or 'unknown'}'. Only PDF (.pdf) and Word (.docx) files are accepted."
        )

    if not content:
        raise ResumeValidationError("The uploaded file is empty.")
    if len(content) > MAX_FILE_BYTES:
        raise ResumeValidationError("File is too large. Maximum allowed resume size is 5 MB.")

    # Verify magic bytes so renamed non-resume files are rejected
    if ext == ".pdf" and not content[:8].lstrip().startswith(b"%PDF"):
        raise ResumeValidationError("Invalid PDF file. Please upload a valid .pdf resume.")
    if ext == ".docx" and not content[:4].startswith(b"PK\x03\x04"):
        raise ResumeValidationError("Invalid Word (.docx) file. Please upload a valid .docx resume.")

    return ext


def extract_text_from_pdf(content: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    except Exception as exc:
        raise ResumeValidationError(f"Could not read PDF content: {exc}")


def extract_text_from_docx(content: bytes) -> str:
    try:
        doc = Document(io.BytesIO(content))
        parts: List[str] = []
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text.strip())
        # Also read table cells (common in modern two-column Word resumes)
        for table in doc.tables:
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_cells:
                    parts.append(" | ".join(dict.fromkeys(row_cells)))
        return "\n".join(parts).strip()
    except Exception as exc:
        raise ResumeValidationError(f"Could not read Word (.docx) content: {exc}")


def _extract_email(text: str) -> str:
    match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return match.group(0).strip().lower() if match else ""


def _parse_date_candidate(raw: str) -> str:
    s = raw.strip().replace(",", " ")
    s = re.sub(r"(\d{1,2})(?:st|nd|rd|th)\b", r"\1", s, flags=re.I)
    s = re.sub(r"\s+", " ", s)

    # 1. YYYY-MM-DD or YYYY/MM/DD
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1950 <= y <= 2015:
            try:
                return datetime(y, mo, d).strftime("%Y-%m-%d")
            except ValueError:
                return ""

    # 2. DD-MM-YYYY or DD/MM/YYYY (or MM-DD-YYYY if middle > 12)
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$", s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1950 <= y <= 2015:
            if b <= 12 and a <= 31:
                try:
                    return datetime(y, b, a).strftime("%Y-%m-%d")
                except ValueError:
                    pass
            if a <= 12 and b <= 31:
                try:
                    return datetime(y, a, b).strftime("%Y-%m-%d")
                except ValueError:
                    pass

    # 3. DD Month YYYY (e.g. 20 March 2006)
    m = re.match(r"^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$", s)
    if m:
        d, mon_str, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        mo = MONTH_MAP.get(mon_str)
        if mo and 1950 <= y <= 2015:
            try:
                return datetime(y, mo, d).strftime("%Y-%m-%d")
            except ValueError:
                return ""

    # 4. Month DD YYYY (e.g. March 20 2006)
    m = re.match(r"^([A-Za-z]+)\s+(\d{1,2})\s+(\d{4})$", s)
    if m:
        mon_str, d, y = m.group(1).lower(), int(m.group(2)), int(m.group(3))
        mo = MONTH_MAP.get(mon_str)
        if mo and 1950 <= y <= 2015:
            try:
                return datetime(y, mo, d).strftime("%Y-%m-%d")
            except ValueError:
                return ""

    return ""


def _extract_birth_date(text: str) -> str:
    date_regex = (
        r"(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}"
        r"|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}"
        r"|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9},?\s+\d{4}"
        r"|[A-Za-z]{3,9}\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4})"
    )

    # Priority 1: Explicitly labeled DOB line
    labeled = re.finditer(
        rf"(?:date\s*of\s*birth|birth\s*date|d\.?\s*o\.?\s*b\.?|birthday|born)\s*[:\-–|]?\s*({date_regex})",
        text,
        flags=re.I,
    )
    for m in labeled:
        parsed = _parse_date_candidate(m.group(1))
        if parsed:
            return parsed

    # Priority 2: Look line-by-line near DOB keywords
    for line in text.splitlines():
        if re.search(r"\b(dob|d\.o\.b|birth|born)\b", line, flags=re.I):
            for m in re.finditer(date_regex, line, flags=re.I):
                parsed = _parse_date_candidate(m.group(0))
                if parsed:
                    return parsed

    return ""


def _extract_name(text: str, email: str) -> str:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]

    for line in lines[:10]:
        # Split pipes/bullets in case header is "Kartik Tiwari | Python Developer"
        candidate = re.split(r"[|•·]", line)[0].strip()
        if not candidate or len(candidate) > 45:
            continue
        if any(ch.isdigit() for ch in candidate) or "@" in candidate or "http" in candidate.lower():
            continue

        words = candidate.split()
        if not (2 <= len(words) <= 4):
            continue
        if any(w.lower().strip(".,:") in NON_NAME_WORDS for w in words):
            continue
        if all(re.match(r"^[A-Za-z][A-Za-z'.-]*$", w) for w in words):
            return candidate.title() if candidate.isupper() else candidate

    # Fallback: derive readable name if email looks like firstname.lastname@...
    if email:
        local = email.split("@")[0]
        parts = [p for p in re.split(r"[._-]+", local) if p.isalpha() and len(p) > 1]
        if 2 <= len(parts) <= 3:
            return " ".join(p.title() for p in parts)

    return ""


def _extract_skills(text: str) -> List[str]:
    found: List[str] = []
    for label, pattern in SKILL_PATTERNS:
        if re.search(pattern, text, flags=re.I):
            found.append(label)

    # Careful check for standalone "C" language (avoid matching middle initials like "C.")
    if re.search(r"(?:^|[\s,|/•(])C(?=$|[\s,|/•)])", text) and ("C++" in found or "Python" in found or "Java" in found):
        if "C" not in found:
            found.append("C")

    return found


def _infer_interests(skills: List[str]) -> str:
    s = {sk.lower() for sk in skills}
    interests: List[str] = []
    if s & {"machine learning", "deep learning", "scikit-learn", "tensorflow", "pytorch", "opencv", "yolo", "agentic ai", "generative ai", "llms"}:
        interests.append("AI & Machine Learning")
    if s & {"data analytics", "data science", "pandas", "numpy", "power bi", "tableau", "plotly", "sql"}:
        interests.append("Data Analytics")
    if s & {"react", "next.js", "javascript", "typescript", "html5", "css3", "tailwind css", "node.js", "fastapi", "django", "flask"}:
        interests.append("Full-Stack Web Development")
    if s & {"agentic ai", "n8n", "make", "langchain"}:
        interests.append("AI Automation")
    if s & {"cyber security"}:
        interests.append("Cybersecurity")
    if s & {"blockchain"}:
        interests.append("Web3 & Blockchain")
    return ", ".join(dict.fromkeys(interests))


async def _refine_with_gemini(text: str) -> Optional[Dict[str, Any]]:
    """Optional Gemini 2.5 Flash extraction if GEMINI_API_KEY is configured."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    prompt = (
        "Extract ONLY factual fields present in this resume text and return strict JSON with keys: "
        '"name" (string), "email" (string), "birth_date" (YYYY-MM-DD string or ""), '
        '"skills" (array of concise skill strings), "interests" (short comma-separated focus domains). '
        "If a field is not present, return empty string or empty array. Do not invent data.\n\n"
        f"RESUME TEXT:\n{text[:7000]}"
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
    }

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                return None
            data = resp.json()
            raw_json = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return parsed
    except Exception:
        return None
    return None


async def parse_resume_bytes(filename: str, content: bytes) -> Dict[str, Any]:
    """Validates and extracts structured profile fields from a PDF or DOCX resume."""
    ext = validate_resume_file(filename, content)
    text = extract_text_from_pdf(content) if ext == ".pdf" else extract_text_from_docx(content)

    if len(text.strip()) < 20:
        raise ResumeValidationError(
            "No readable text was found in this file. If it is a scanned image PDF, please upload a text-based PDF or .docx."
        )

    # Fast deterministic extraction first
    email = _extract_email(text)
    birth_date = _extract_birth_date(text)
    name = _extract_name(text, email)
    skills = _extract_skills(text)
    interests = _infer_interests(skills)

    # Optional Gemini refinement (merges cleanly without losing deterministic hits)
    ai_data = await _refine_with_gemini(text)
    if ai_data:
        if isinstance(ai_data.get("name"), str) and ai_data["name"].strip():
            name = ai_data["name"].strip()
        if isinstance(ai_data.get("email"), str) and "@" in ai_data["email"]:
            email = ai_data["email"].strip().lower()
        if isinstance(ai_data.get("birth_date"), str) and ai_data["birth_date"].strip():
            normalized_dob = _parse_date_candidate(ai_data["birth_date"])
            if normalized_dob:
                birth_date = normalized_dob
        if isinstance(ai_data.get("skills"), list):
            seen_lower = {s.lower() for s in skills}
            for item in ai_data["skills"]:
                clean = str(item).strip()
                if clean and len(clean) <= 35 and clean.lower() not in seen_lower:
                    skills.append(clean)
                    seen_lower.add(clean.lower())
        if isinstance(ai_data.get("interests"), str) and ai_data["interests"].strip():
            interests = ai_data["interests"].strip()

    missing_fields: List[str] = []
    if not name:
        missing_fields.append("Full name")
    if not email:
        missing_fields.append("Email ID")
    if not birth_date:
        missing_fields.append("Date of birth")
    if not skills:
        missing_fields.append("Skills")

    return {
        "filename": filename,
        "file_type": "PDF" if ext == ".pdf" else "Word (.docx)",
        "name": name,
        "email": email,
        "birth_date": birth_date,
        "skills": ", ".join(skills[:20]),
        "skills_list": skills[:20],
        "interests": interests,
        "missing_fields": missing_fields,
    }