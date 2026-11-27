"""Step 121: Public publishing readiness. Sab jaanch ek report mein. Kuch badalta nahi.
Usage: python -m scripts.public_readiness  ->  output/public_readiness.json"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_mod(mod):
    p = subprocess.run([sys.executable, "-m", mod], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def parse_natija(text):
    return "Natija: tayar" in text


def acceptance_reports(root=ROOT):
    out = {}
    for f in sorted((Path(root) / "output" / "acceptance").glob("*/*_acceptance.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            out[f.parent.name] = bool(d.get("passed"))
        except (OSError, ValueError):
            out[f.parent.name] = False
    return out


def summarize(items):
    bad = [k for k, (ok, _) in items.items() if not ok]
    return {"ready_for_audit": not bad, "problems": bad}


def main():
    items = {}
    code, text = run_mod("scripts.preflight_public")
    items["preflight_public"] = (code == 0 and parse_natija(text), text.strip().splitlines()[-1:] or [""])
    code, text = run_mod("scripts.compliance_check")
    items["compliance_check"] = (code == 0, text.strip().splitlines()[-3:])
    legal = ROOT / "docs" / "legal"
    n = len(list(legal.glob("*"))) if legal.is_dir() else 0
    items["legal_templates"] = (n >= 3, [f"{n} files in docs/legal"])
    tokens = ROOT / "data" / "tokens"
    has = tokens.is_dir() and any(tokens.iterdir())
    items["youtube_token_file"] = (has, ["token file maujood" if has else "connect_youtube chalayen"])
    acc = acceptance_reports()
    items["live_acceptance"] = (bool(acc) and all(acc.values()), [f"{k}: {'pass' if v else 'FAIL'}" for k, v in acc.items()] or ["koi acceptance report nahi"])
    summary = summarize(items)
    rep = {"items": {k: {"ok": ok, "detail": d} for k, (ok, d) in items.items()}, **summary,
           "manual": ["Google Cloud mein app Published (Testing nahi)", "Privacy policy aur Terms online link",
                      "YouTube API compliance audit pass", "Har video approve se pehle khud dekhein",
                      "Commercial license: Edge TTS UNVERIFIED, Gemini TTS Preview terms",
                      "Phir Settings mein DEFAULT_PRIVACY=public (LONG_AUTO_APPROVE band rakhein)"]}
    out = ROOT / "output" / "public_readiness.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("=== PUBLIC READINESS ===")
    for k, (ok, d) in items.items():
        print(f"  [{'OK' if ok else 'FAIL'}] {k}: {' | '.join(map(str, d))}")
    print("\nManual (code se nahi hota):")
    for m in rep["manual"]:
        print(" -", m)
    print("\nNatija:", "code ki taraf se tayar" if summary["ready_for_audit"] else "baqi: " + ", ".join(summary["problems"]))
    print("Report:", out)


if __name__ == "__main__":
    main()
