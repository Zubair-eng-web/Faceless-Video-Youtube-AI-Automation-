from pathlib import Path
import shutil, time
f = Path("app/services/publisher.py")
bk = Path("backups_local") / ("publisher_" + time.strftime("%Y%m%d_%H%M%S") + ".py")
shutil.copy2(f, bk)
t = f.read_text(encoding="utf-8")
pairs = {
 "Is video ka channel nahi hai, isliye YouTube par nahi ja sakti": "This video has no YouTube channel, so it cannot be uploaded.",
 "Video file disk par nahi mili": "Video file not found on disk",
 "Video ka SEO data nahi hai": "Video has no SEO data",
 "Compliance guard ne roka: ": "Blocked by the compliance guard: ",
}
for k, v in pairs.items():
    print(("ok  " if k in t else "MISS"), k[:50])
    t = t.replace(k, v)
f.write_text(t, encoding="utf-8", newline="")