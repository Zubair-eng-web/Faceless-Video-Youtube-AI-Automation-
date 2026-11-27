"""API error messages Roman Urdu -> English (app/api/*.py). Pehle backup banata hai."""
import shutil, time
from pathlib import Path

PAIRS = {
 "File data kharab hai": "Invalid file data",
 "File %s MB se badi hai": "File is larger than %s MB",
 "File 25 MB se badi hai": "File is larger than 25 MB",
 "File ki qism support nahi": "Unsupported file type",
 "File ka data sahi nahi": "Invalid file data",
 "File nahi mili": "File not found",
 "Is video ka script folder nahi mila, Generate se nayi video banayein": "Script folder not found for this video. Generate a new video.",
 "Is video ka script folder nahi mila": "Script folder not found for this video",
 "Is video ka run folder nahi mila": "Run folder not found for this video",
 "Is video ka thumbnail nahi hai": "This video has no thumbnail",
 "Is video ki file ya run folder maujood nahi": "Video file or run folder is missing",
 "Backup sirf admin kar sakta hai": "Only an admin can run backups",
 "Temp safai sirf admin kar sakta hai": "Only an admin can clean temp files",
 "Ye sirf admin ke liye hai": "Admin only",
 "Abhi originality check nahi hua": "Originality check has not been run yet",
 "Channel nahi mila": "Channel not found",
 "Clip nahi mili": "Clip not found",
 "Draft nahi mila": "Draft not found",
 "Draft khali hai": "Draft is empty",
 "Draft ki zaban ghalat hai": "Draft language is invalid",
 "Job nahi mila": "Job not found",
 "Notification nahi mili": "Notification not found",
 "Run folder nahi mila": "Run folder not found",
 "Series nahi mili": "Series not found",
 "storyboard.json nahi mila (ye sirf Short runs mein hota hai)": "storyboard.json not found (only Short runs have it)",
 "Thumbnail nahi mila": "Thumbnail not found",
 "Video file nahi mili": "Video file not found",
 "Video nahi mili": "Video not found",
 "Ye documentary video nahi hai": "This is not a documentary video",
 "Ye long-form video nahi hai": "This is not a long-form video",
 "Ye multi-topic video nahi hai": "This is not a multi-topic video",
 "Ye news/talk show video nahi hai": "This is not a news/talk show video",
 "Ye story video nahi hai": "This is not a story video",
 "Multi-Topic outline approve nahi hui": "Multi-Topic outline is not approved",
 "Outline abhi approve nahi hui. Pehle approve karein.": "Outline is not approved yet. Approve it first.",
 "Render chal raha hai, khatam hone dein": "A render is running. Wait for it to finish.",
 "Render pehle se chal raha hai": "A render is already running",
 "Script abhi approve nahi hui. Pehle review karke approve karein.": "Script is not approved yet. Review and approve it first.",
 "Status '%s' mein scene edit nahi ho sakta": "Scene editing is not allowed in status '%s'",
 "mein delete nahi ho sakti, pehle khatam hone dein": "cannot be deleted in this status. Wait for it to finish.",
 "mein cancel nahi ho sakta": "cannot be cancelled in this status",
 "Ye video YouTube par hai. Delete sirf is app se hoga (force=true), YouTube par rahegi": "This video is on YouTube. Delete only removes it from this app (force=true); it stays on YouTube.",
 "Ye check is video ki report mein nahi hai": "This check is not in the video's report",
 "Chapters mein ghalat number hai": "Invalid chapter number",
 "Draft ki zaban ghalat hai": "Draft language is invalid",
 "Duration 10, 15 ya 20 minute honi chahiye": "Duration must be 10, 15 or 20 minutes",
 "Fictional mode ke liye tasdeeq zaroori hai: sab kuch farzi hai": "Fictional mode needs confirmation that everything is fictional",
 "Long video ke liye topic (kam az kam 3 harf) zaroori hai": "A long video needs a topic (at least 3 characters)",
 "redo ke liye video_id dena zaroori hai": "video_id is required for redo",
 "Message khali hai": "Message is empty",
 "Restore ke liye confirm zaroori hai": "Restore needs confirmation",
 "Script ka format galat hai: ": "Invalid script format: ",
 "Shayari %d second se lambi hai, chhoti karein": "Shayari is longer than %d seconds. Shorten it.",
 "Story bohot chhoti hai": "Story is too short",
 "Story bohot lambi hai (": "Story is too long (",
 " scenes, hadd ": " scenes, limit ",
 "/story/analyze ke parts dekhein aur chapters bhej kar ek ek part banayein.": "Check the parts in /story/analyze and send chapters to build one part at a time.",
 "Story ka haq tasdeeq karna zaroori hai (apni ho ya istemal ki ijazat ho)": "Confirm you have the rights to this story (your own or permitted to use)",
 "Story mein koi scene nahi mila": "No scenes found in the story",
 "Topic ya channel dena zaroori hai": "A topic or channel is required",
 "Topic ya niche (ya niche wala channel) dena zaroori hai": "A topic or niche (or a channel with a niche) is required",
 "Zaban in mein se ho: ": "Language must be one of: ",
 "AI draft nahi bana: %s": "Could not create AI draft: %s",
 "AI jawab nahi de saka: ": "AI could not respond: ",
 "Audio nahi bani: %s": "Could not create audio: %s",
 "Gemini annotation fail: ": "Gemini annotation failed: ",
 "Research fail: ": "Research failed: ",
 "Title suggestions fail: ": "Title suggestions failed: ",
 "Is video ki file ya run folder maujood nahi": "Video file or run folder is missing",
 "Save ho gaya. AUTO_*, privacy aur limit ke liye API server restart karein.": "Saved. Restart the API server for AUTO_*, privacy and limit changes.",
}

root = Path("app/api")
bk = Path("backups_local") / ("api_msgs_" + time.strftime("%Y%m%d_%H%M%S"))
bk.mkdir(parents=True, exist_ok=True)
for f in root.glob("*.py"):
    shutil.copy2(f, bk / f.name)

order = sorted(PAIRS, key=len, reverse=True)
total = 0
used = set()
for f in sorted(root.glob("*.py")):
    t = f.read_text(encoding="utf-8")
    o = t
    for k in order:
        if k in t:
            used.add(k)
            total += t.count(k)
            t = t.replace(k, PAIRS[k])
    if t != o:
        f.write_text(t, encoding="utf-8", newline="")
        print("updated", f.name)
print("replacements:", total)
print("backup:", bk)
for k in order:
    if k not in used:
        print("not found (ok):", k[:60])