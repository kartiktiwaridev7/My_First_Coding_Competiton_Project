import sqlite3
import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from typing import Optional, Tuple, Dict, Any

DB_PATH = "opportunityx.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Creates the users and sessions tables automatically on server startup."""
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
        conn.commit()


def hash_password(password: str) -> str:
    """Salts and hashes passwords using PBKDF2-HMAC-SHA256 (never stores plain text)."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    ).hex()
    return f"{salt}${dk}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Checks a login password against the stored salted hash."""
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
    """Inserts a new user into SQLite. Rejects duplicate email addresses."""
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
    """Finds user by email and checks if the password matches."""
    clean_email = email.strip().lower()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, birth_date, email, password_hash FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()

    if not row:
        return None
    if not verify_password(password, row["password_hash"]):
        return None

    return {
        "id": row["id"],
        "name": row["name"],
        "birth_date": row["birth_date"],
        "email": row["email"],
    }


def create_session(user_id: int) -> str:
    """Generates a secure random login token stored in the database."""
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
    """Returns the logged-in user for a valid session cookie, or None."""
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
    """Deletes a session token when the user logs out."""
    if not token:
        return
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()