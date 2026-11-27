"""Pre-upload checklist (Task 94): auto jaanch + manual ticks. compliance.check_compliance shayari videos par ise chalata hai."""
from pathlib import Path

from app.services import compliance
from app.services import originality
from app.services import shayari_core as core
from app.services import shayari_ledger as ledger
from app.services import shayari_similarity as sim
from app.services import shayari_text as text_mod

REPORT_FILE = "shayari_checklist.json"
TICKS_FILE = "shayari_ticks.json"
MANUAL = {
    "text_rights_confirmed": "Shayari ke rights (shayar ya ijazat) dobara confirm kiye",
    "voice_terms_checked": "Awaaz (Edge TTS ya recording) ke terms/ijazat check kar liye",
    "music_reviewed": "Music sun li, kisi mashhoor gaane jaisi nahi lagti",
    "visuals_reviewed": "Clips/visuals dekh liye, license aur credits theek hain",
    "disclosure_set": "YouTube par altered/synthetic content disclosure ka faisla kar liya",
    "final_watch": "Poori video khud dekh li",
}


def load_ticks(run_dir) -> dict:
    d = core.read_json(Path(run_dir) / TICKS_FILE)
    return dict(d) if isinstance(d, dict) else {}


def set_tick(run_dir, key, done=True) -> dict:
    if key not in MANUAL:
        raise ValueError("Tick ka naam galat hai. Maujood: " + ", ".join(MANUAL))
    ticks = load_ticks(run_dir)
    ticks[key] = bool(done)
    core.write_json(Path(run_dir) / TICKS_FILE, ticks)
    return ticks


def build_checklist(db_path, run_dir, runs_root=None) -> dict:
    run = Path(run_dir)
    ticks = load_ticks(run)
    blocking, warnings = [], []
    poem = text_mod.load_poem(run)
    if not isinstance(poem, dict):
        raise core.ShayariError("shayari_poem.json nahi mili")

    rights = text_mod.validate_rights(poem.get("rights"))
    blocking.extend("rights: " + b for b in rights["blocking"])
    warnings.extend("rights: " + w for w in rights["warnings"])

    try:
        s = sim.check_similarity(run, runs_root=runs_root, db_path=db_path)
        blocking.extend("similarity: " + b for b in s["blocking"])
        warnings.extend("similarity: " + w for w in s["warnings"])
    except Exception as exc:  # noqa: BLE001
        warnings.append("similarity jaanch chal nahi saki: %s" % str(exc)[:100])

    if db_path:
        for a in ledger.unlicensed_assets(db_path, run_dir=str(run_dir)):
            if a["asset_type"] == "voice":
                if not ticks.get("voice_terms_checked"):
                    blocking.append("ledger: awaaz ka license UNVERIFIED hai (voice_terms_checked tick karein)")
            else:
                warnings.append("ledger: %s (%s) ka license saaf nahi" % (a["name"], a["asset_type"]))

    from app.services import shayari_grounded as grounded
    gb, gw = grounded.evaluate(grounded.load_report(run), str((poem.get("rights") or {}).get("type") or ""))
    blocking.extend(gb)
    warnings.extend(gw)

    rep = originality.load_report(run)
    if rep is None:
        warnings.append("originality check abhi nahi hua")
    elif rep.get("verdict") == "weak":
        warnings.append("originality score kam hai (%s/10)" % rep.get("score"))
    if not compliance.synthetic_disclosure():
        warnings.append("SYNTHETIC_DISCLOSURE=true nahi hai (.env), AI awaaz/visuals ke liye socha hua faisla likhein")

    manual = [{"key": k, "label": v, "done": bool(ticks.get(k))} for k, v in MANUAL.items()]
    for m in manual:
        if not m["done"]:
            blocking.append("manual tick baqi: " + m["label"])
    report = {"ok": not blocking, "blocking": blocking, "warnings": warnings, "manual": manual}
    core.write_json(run / REPORT_FILE, report)
    return report