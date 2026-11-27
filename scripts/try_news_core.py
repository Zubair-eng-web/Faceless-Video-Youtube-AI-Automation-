"""Task 107a demo: sample script, validation, timeline aur ASS. Network nahi.
Usage: python -m scripts.try_news_core"""
from pathlib import Path

from app.services import news_core as nc


def main():
    s = nc.NewsScript(
        title="Kalpanik Khabarnama", format="talk_show", mode="fictional",
        speakers=[nc.Speaker("h", "Aria Vale", "host", "Host"),
                  nc.Speaker("g", "Dr Imaginary", "guest", "Fictional Guest")],
        lines=[nc.Line("h", "Welcome to tonight's fictional show."),
               nc.Line("g", "Thank you, this is an invented story."),
               nc.Line("h", "Let us begin.")],
        ticker=["All people and events here are fictional", "Not real news"])
    nc.assign_voices(s)
    errs = nc.validate(s)
    print("Masle:", errs or "koi nahi")
    out = Path("output/news_demo")
    out.mkdir(parents=True, exist_ok=True)
    nc.save(s, out / "script.json")
    (out / "overlay.ass").write_text(nc.build_ass(s), encoding="utf-8")
    print("Total seconds:", round(nc.total_seconds(s), 1))
    print("Banaya:", out / "script.json", out / "overlay.ass")


if __name__ == "__main__":
    main()