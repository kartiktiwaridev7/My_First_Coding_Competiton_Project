import json
import os
import sqlite3
import hashlib
import hmac
import secrets
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple, Dict, Any, List

DB_PATH = "opportunityx.db"
SESSION_TTL_DAYS = 7

RAW_DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if RAW_DATABASE_URL.startswith("postgres://"):
    RAW_DATABASE_URL = RAW_DATABASE_URL.replace("postgres://", "postgresql://", 1)

USE_POSTGRES = bool(RAW_DATABASE_URL)

if USE_POSTGRES:
    import psycopg2
    import psycopg2.extras
    INTEGRITY_ERRORS = (sqlite3.IntegrityError, psycopg2.IntegrityError)
else:
    INTEGRITY_ERRORS = (sqlite3.IntegrityError,)

PH = "%s" if USE_POSTGRES else "?"

DEFAULT_PROFILE = {
    "categories": ["internship", "hackathon"],
    "skills": "Python, Machine Learning, FastAPI, React",
    "interests": "Agentic AI, Generative AI, Web Automation, SaaS Startups",
    "preferences": "Remote or India, paid stipend or cash prizes, student/fresher friendly",
    "max_sites": 2,
    "custom_urls": "",
}


@contextmanager
def get_db():
    """Opens a PostgreSQL (production) or SQLite (local) connection and guarantees cleanup."""
    if USE_POSTGRES:
        conn = psycopg2.connect(RAW_DATABASE_URL)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

    try:
        yield conn, cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def init_db() -> None:
    """Creates users, sessions, and user_profiles tables on startup."""
    id_col = "SERIAL PRIMARY KEY" if USE_POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"

    with get_db() as (_, cur):
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS users (
                id {id_col},
                name TEXT NOT NULL,
                birth_date TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        cur.execute(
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
        with get_db() as (_, cur):
            cur.execute(
                f"""
                INSERT INTO users (name, birth_date, email, password_hash, created_at)
                VALUES ({PH}, {PH}, {PH}, {PH}, {PH})
                """,
                (clean_name, clean_dob, clean_email, pw_hash, now),
            )
        return True, "Account created successfully!"
    except INTEGRITY_ERRORS:
        return False, "An account with this email already exists. Please log in."


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    clean_email = email.strip().lower()
    with get_db() as (_, cur):
        cur.execute(
            f"SELECT id, name, birth_date, email, password_hash FROM users WHERE email = {PH}",
            (clean_email,),
        )
        row = cur.fetchone()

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
    with get_db() as (_, cur):
        cur.execute(
            f"INSERT INTO sessions (token, user_id, created_at) VALUES ({PH}, {PH}, {PH})",
            (token, user_id, now),
        )
    return token


def get_user_by_session(token: Optional[str]) -> Optional[Dict[str, Any]]:
    if not token:
        return None

    with get_db() as (_, cur):
        cur.execute(
            f"""
            SELECT u.id, u.name, u.birth_date, u.email, s.created_at AS session_created_at
            FROM sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = {PH}
            """,
            (token,),
        )
        row = cur.fetchone()

    if not row:
        return None

    # Enforce server-side session expiration
    try:
        created_dt = datetime.fromisoformat(row["session_created_at"])
        if created_dt.tzinfo is None:
            created_dt = created_dt.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - created_dt > timedelta(days=SESSION_TTL_DAYS):
            delete_session(token)
            return None
    except Exception:
        delete_session(token)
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
    with get_db() as (_, cur):
        cur.execute(f"DELETE FROM sessions WHERE token = {PH}", (token,))


def get_user_profile(user_id: int) -> Dict[str, Any]:
    """Returns the user's saved search profile, or sensible defaults."""
    with get_db() as (_, cur):
        cur.execute(
            f"""
            SELECT categories, skills, interests, preferences, max_sites, custom_urls
            FROM user_profiles
            WHERE user_id = {PH}
            """,
            (user_id,),
        )
        row = cur.fetchone()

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
    """Updates user account fields (optional) and saves search criteria."""
    now = datetime.now(timezone.utc).isoformat()
    clean_cats = categories if categories else list(DEFAULT_PROFILE["categories"])
    safe_sites = max(1, min(3, int(max_sites or 2)))

    with get_db() as (_, cur):
        if name is not None and name.strip():
            cur.execute(
                f"UPDATE users SET name = {PH} WHERE id = {PH}",
                (name.strip(), user_id),
            )
        if birth_date is not None and birth_date.strip():
            cur.execute(
                f"UPDATE users SET birth_date = {PH} WHERE id = {PH}",
                (birth_date.strip(), user_id),
            )
        if email is not None and email.strip():
            clean_email = email.strip().lower()
            if "@" not in clean_email or "." not in clean_email:
                raise ValueError("Please enter a valid email address.")
            try:
                cur.execute(
                    f"UPDATE users SET email = {PH} WHERE id = {PH}",
                    (clean_email, user_id),
                )
            except INTEGRITY_ERRORS:
                raise ValueError("That email ID is already registered to another account.")

        cur.execute(
            f"""
            INSERT INTO user_profiles (
                user_id, categories, skills, interests, preferences, max_sites, custom_urls, updated_at
            )
            VALUES ({PH}, {PH}, {PH}, {PH}, {PH}, {PH}, {PH}, {PH})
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

    return get_user_profile(user_id)