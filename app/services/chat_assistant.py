"""Chat assistant: topic ideas, prompt aur guide. Gemini ka jawab schema mein aata hai."""
from pydantic import BaseModel, Field

MAX_TURNS = 8
MAX_CHARS = 1500
MAX_SUGGESTIONS = 5

SYSTEM = (
    "You are the assistant inside 'Faceless Video AI', an app that makes faceless educational YouTube videos "
    "(Shorts 9:16 of 15-90 seconds, Long videos 16:9 of 3-20 minutes) from a topic. "
    "Help the user with: topic ideas, specific video titles, which format fits, and how to use the app "
    "(Create Video page, Videos page to review and approve, Settings). "
    "Rules: suggest only educational, factual, original topics; remind the user that AI can make factual mistakes "
    "so they must review a video before approving it; never promise views or income. "
    "Reply in the user's language (if they write Roman Urdu or Hindi, reply in Roman Urdu). Keep replies short and practical. "
    "Put ready-to-make video ideas in 'suggestions' (max 5): topic = a clear specific title-like topic in English, "
    "kind = 'short' or 'long', minutes = 3-20 (only for long). Leave suggestions empty if the user did not ask for ideas."
)


class Suggestion(BaseModel):
    topic: str
    kind: str = "short"
    minutes: int = 10


class ChatReply(BaseModel):
    reply: str
    suggestions: list[Suggestion] = Field(default_factory=list)


def build_prompt(message: str, history) -> str:
    lines = []
    for turn in list(history or [])[-MAX_TURNS:]:
        role = "User" if turn.get("role") == "user" else "Assistant"
        lines.append(f"{role}: {str(turn.get('content', ''))[:MAX_CHARS]}")
    lines.append(f"User: {message.strip()[:MAX_CHARS]}")
    return "Conversation so far:\n" + "\n".join(lines) + "\n\nReply to the last User message."


def clean(reply: ChatReply) -> ChatReply:
    out = []
    for s in reply.suggestions:
        topic = " ".join((s.topic or "").split())
        if not topic:
            continue
        kind = s.kind.strip().lower() if s.kind else "short"
        kind = kind if kind in ("short", "long") else "short"
        out.append(Suggestion(topic=topic[:150], kind=kind, minutes=max(3, min(20, int(s.minutes or 10)))))
    return ChatReply(reply=reply.reply.strip(), suggestions=out[:MAX_SUGGESTIONS])


def chat(client, message: str, history=()) -> ChatReply:
    if not (message or "").strip():
        raise ValueError("Message khali hai")
    reply = client.generate_json(build_prompt(message, history), ChatReply, system=SYSTEM, temperature=0.7)
    return clean(reply)
