"""Story-to-Video panel (Task 105): story paste karein, jaanch karein, video banayen."""
import streamlit as st

try:
    from dashboard.api_client import ApiError
except ImportError:
    from api_client import ApiError

LANGS = ["English", "Urdu", "Hindi", "Arabic", "Spanish", "French"]


def parse_characters(text: str) -> list[dict]:
    """Har line: Naam | role | description"""
    out = []
    for line in (text or "").splitlines():
        p = [x.strip() for x in line.split("|")]
        if p and p[0]:
            out.append({"name": p[0], "role": p[1] if len(p) > 1 else "", "description": p[2] if len(p) > 2 else ""})
    return out


def parse_locations(text: str) -> list[dict]:
    """Har line: Jagah | description"""
    out = []
    for line in (text or "").splitlines():
        p = [x.strip() for x in line.split("|")]
        if p and p[0]:
            out.append({"name": p[0], "description": p[1] if len(p) > 1 else ""})
    return out


def part_label(numbers: list[int]) -> str:
    return f"Chapters {numbers[0]}-{numbers[-1]}" if len(numbers) > 1 else f"Chapter {numbers[0]}"


def _post(client, path, body):
    return client._request("POST", path, json=body).json()


def render(client) -> None:
    st.subheader("Story to Video")
    st.caption("Apni kahani paste karein. Chapters ('Chapter 1', 'Part II', 'باب 1') aur scenes khud ban jate hain. "
               "Narration ek hi awaaz mein hogi, aur fact-check nahi chalta (kahani fiction hai).")
    title = st.text_input("Story ka title", key="story_title")
    language = st.selectbox("Language", LANGS, key="story_lang")
    text = st.text_area("Story", height=300, key="story_text")
    c1, c2 = st.columns(2)
    chars = c1.text_area("Kirdar (har line: Naam | role | description)", height=110, key="story_chars")
    locs = c2.text_area("Jagahein (har line: Naam | description)", height=110, key="story_locs")
    body = {"title": title, "text": text, "language": language,
            "characters": parse_characters(chars), "locations": parse_locations(locs)}

    if st.button("Story ki jaanch karein", key="story_analyze"):
        try:
            st.session_state["story_analysis"] = _post(client, "/story/analyze", body)
        except ApiError as exc:
            st.error(str(exc))
    info = st.session_state.get("story_analysis")
    if not info:
        return
    s = info["stats"]
    st.info(f"{s['chapters']} chapters, {s['scenes']} scenes, {s['words']} words. "
            f"Andaza: {info['minutes']} minute, {info['narration_scenes']} narration scenes.")
    parts = info["parts"]
    options = {"Poori story": None}
    if len(parts) > 1:
        st.warning("Story lambi hai, parts mein banayen. Har part ek alag video hogi.")
        options = {f"Part {i} ({part_label(p)})": p for i, p in enumerate(parts, start=1)}
    pick = st.selectbox("Kya banayen", list(options), key="story_part")
    rights = st.checkbox("Ye story meri apni hai ya mere paas istemal ki ijazat hai", key="story_rights")
    if st.button("Video banayen", type="primary", key="story_go", disabled=not rights):
        try:
            job = _post(client, "/story/generate", {**body, "chapters": options[pick], "rights_confirmed": True})
            st.success(f"Job #{job['id']} shuru ho gaya. Videos page par progress dekhein.")
        except ApiError as exc:
            st.error(str(exc))