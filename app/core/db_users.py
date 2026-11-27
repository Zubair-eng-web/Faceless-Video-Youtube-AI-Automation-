"""Users aur ownership. user_id khali (NULL) = purana data, admin ka."""
from app.core.db import _now, connect

OWNED = ("channels", "videos", "series")


def ensure_user(db_path, user) -> None:
    """Supabase user ko users table mein likhna/update karna. Service (API_TOKEN) user ko nahi."""
    if not user or user.get("id") in (None, "", "service"):
        return
    with connect(db_path) as con:
        con.execute(
            "INSERT INTO users (id, email, role, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET email = excluded.email, role = excluded.role",
            (user["id"], user.get("email", ""), user.get("role", "user"), _now()))


def get_user(db_path, user_id):
    with connect(db_path) as con:
        row = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def list_users(db_path) -> list[dict]:
    with connect(db_path) as con:
        return [dict(r) for r in con.execute("SELECT * FROM users ORDER BY created_at").fetchall()]


def is_admin(user) -> bool:
    return bool(user) and user.get("role") == "admin"


def owner_filter(user):
    """Admin ke liye None (sab dikhao), warna user ki id."""
    return None if is_admin(user) else (user or {}).get("id")


def can_see(row, user) -> bool:
    """Admin sab dekhta hai; user sirf apni rows."""
    if is_admin(user):
        return True
    return bool(user) and row.get("user_id") == user.get("id")


def set_owner(db_path, table: str, row_id: int, user) -> None:
    """Nayi row ka malik likhna. Admin/service ki rows NULL rehti hain."""
    if table not in OWNED:
        raise ValueError("Ye table user ke hisab se nahi hai")
    if is_admin(user) or not user:
        return
    with connect(db_path) as con:
        con.execute(f"UPDATE {table} SET user_id = ? WHERE id = ?", (user["id"], row_id))
