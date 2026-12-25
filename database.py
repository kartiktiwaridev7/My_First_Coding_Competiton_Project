import json
import sqlite3
import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from typing import Optional, Tuple, Dict, Any, List

DB_PATH = "opportunityx.db"

DEFAULT_PROFILE = {
    "categories": ["internship", "hackathon"],
    "skills": "Python, Machine Learning, FastAPI, React",
    "interests": "Agentic AI, Generative AI, Web Automation, SaaS Startups",
    "preferences": "Remote or India, paid stipend or cash prizes, student/fresher friendly",
    "max_sites": 2,
    "custom_urls": "",
}


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Creates users, sessions, and user_profiles tables on startup."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                birth_date TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_profiles (
                user_id INTEGER PRIMARY KEY,
                categories TEXT NOT NULL,
                skills TEXT NOT NULL,
                interests TEXT NOT NULL,
                preferences TEXT NOT NULL,
                max_sites INTEGER NOT NULL DEFAULT 2,
                custom_urls TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    ).hex()
    return f"{salt}${dk}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_dk = stored_hash.split("$", 1)
    except ValueError:
        return False
    computed_dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    ).hex()
    return hmac.compare_digest(computed_dk, expected_dk)


def create_user(name: str, birth_date: str, email: str, password: str) -> Tuple[bool, str]:
    clean_email = email.strip().lower()
    clean_name = name.strip()
    clean_dob = birth_date.strip()
    pw_hash = hash_password(password)
    now = datetime.now(timezone.utc).isoformat()

    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (name, birth_date, email, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_name, clean_dob, clean_email, pw_hash, now),
            )
            conn.commit()
        return True, "Account created successfully!"
    except sqlite3.IntegrityError:
        return False, "An account with this email already exists. Please log in."


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    clean_email = email.strip().lower()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, birth_date, email, password_hash FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()

    if not row or not verify_password(password, row["password_hash"]):
        return None

    return {
        "id": row["id"],
        "name": row["name"],
        "birth_date": row["birth_date"],
        "email": row["email"],
    }


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
            (token, user_id, now),
        )
        conn.commit()
    return token


def get_user_by_session(token: Optional[str]) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.name, u.birth_date, u.email
            FROM sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "name": row["name"],
        "birth_date": row["birth_date"],
        "email": row["email"],
    }


def delete_session(token: Optional[str]) -> None:
    if not token:
        return
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()


def get_user_profile(user_id: int) -> Dict[str, Any]:
    """Returns the user's saved search profile, or sensible defaults."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT categories, skills, interests, preferences, max_sites, custom_urls
            FROM user_profiles
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

    if not row:
        return dict(DEFAULT_PROFILE)

    try:
        categories = json.loads(row["categories"])
        if not isinstance(categories, list) or not categories:
            categories = list(DEFAULT_PROFILE["categories"])
    except Exception:
        categories = list(DEFAULT_PROFILE["categories"])

    return {
        "categories": categories,
        "skills": row["skills"],
        "interests": row["interests"],
        "preferences": row["preferences"],
        "max_sites": row["max_sites"],
        "custom_urls": row["custom_urls"],
    }


def save_user_profile(
    user_id: int,
    categories: List[str],
    skills: str,
    interests: str,
    preferences: str,
    max_sites: int = 2,
    custom_urls: str = "",
    name: Optional[str] = None,
    birth_date: Optional[str] = None,
    email: Optional[str] = None,
) -> Dict[str, Any]:
    """Updates user account fields (optional) and saves search criteria in SQLite."""
    now = datetime.now(timezone.utc).isoformat()
    clean_cats = categories if categories else list(DEFAULT_PROFILE["categories"])
    safe_sites = max(1, min(3, int(max_sites or 2)))

    with get_connection() as conn:
        if name is not None and name.strip():
            conn.execute(
                "UPDATE users SET name = ? WHERE id = ?",
                (name.strip(), user_id),
            )
        if birth_date is not None and birth_date.strip():
            conn.execute(
                "UPDATE users SET birth_date = ? WHERE id = ?",
                (birth_date.strip(), user_id),
            )
        if email is not None and email.strip():
            clean_email = email.strip().lower()
            if "@" not in clean_email or "." not in clean_email:
                raise ValueError("Please enter a valid email address.")
            try:
                conn.execute(
                    "UPDATE users SET email = ? WHERE id = ?",
                    (clean_email, user_id),
                )
            except sqlite3.IntegrityError:
                raise ValueError("That email ID is already registered to another account.")

        conn.execute(
            """
            INSERT INTO user_profiles (
                user_id, categories, skills, interests, preferences, max_sites, custom_urls, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                categories = excluded.categories,
                skills = excluded.skills,
                interests = excluded.interests,
                preferences = excluded.preferences,
                max_sites = excluded.max_sites,
                custom_urls = excluded.custom_urls,
                updated_at = excluded.updated_at
            """,
            (
                user_id,
                json.dumps(clean_cats),
                skills.strip(),
                interests.strip(),
                preferences.strip(),
                safe_sites,
                custom_urls.strip(),
                now,
            ),
        )
        conn.commit()

    return get_user_profile(user_id)