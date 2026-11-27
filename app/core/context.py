"""Request ke login user ka context (db functions isi se filter karte hain)."""
from contextvars import ContextVar

CURRENT_USER = ContextVar("current_user", default=None)


def scoped_user_id():
    """Non-admin user ki id; admin, service ya scheduler (user nahi) ke liye None = sab dikhao."""
    user = CURRENT_USER.get()
    if not user or user.get("role") == "admin":
        return None
    return user.get("id")
