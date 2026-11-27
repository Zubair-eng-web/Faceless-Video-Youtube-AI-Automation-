"""Supabase project ki jaanch: python -m scripts.check_supabase (kuch badalta nahi)."""
import httpx

from app.api.auth import load_env


def main():
    url, key = load_env("SUPABASE_URL").rstrip("/"), load_env("SUPABASE_ANON_KEY")
    print("SUPABASE_URL      :", url or "KHALI")
    print("SUPABASE_ANON_KEY :", "set hai" if key else "KHALI")
    print("ADMIN_EMAILS      :", load_env("ADMIN_EMAILS") or "KHALI")
    if not (url and key):
        return
    try:
        r = httpx.get(f"{url}/auth/v1/settings", headers={"apikey": key}, timeout=10)
    except httpx.HTTPError as exc:
        print("[FAIL] Supabase tak pohanch nahi saka:", exc)
        return
    if r.status_code != 200:
        print(f"[FAIL] HTTP {r.status_code}: URL ya anon key galat hai")
        return
    s = r.json()
    ext = s.get("external", {})
    print("[OK] Supabase project mil gaya")
    print("Email login       :", "on" if ext.get("email") else "OFF (Providers > Email on karein)")
    print("Google login      :", "on" if ext.get("google") else "off (Task 60 mein lagayenge)")
    print("Email verification:", "band (autoconfirm on)" if s.get("mailer_autoconfirm") else "on")
    print("Signup            :", "band" if s.get("disable_signup") else "khula")


if __name__ == "__main__":
    main()
