"""POST /chat: assistant se baat."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.services import chat_assistant
from app.services.gemini_client import GeminiError, make_gemini_client


class Turn(BaseModel):
    role: str
    content: str = ""


class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[Turn] = Field(default_factory=list)


def register_chat_routes(app: FastAPI, client_factory=None) -> None:
    factory = client_factory or make_gemini_client

    @app.post("/chat")
    def chat(body: ChatBody):
        if not body.message.strip():
            raise HTTPException(422, "Message is empty")
        try:
            result = chat_assistant.chat(factory(), body.message, [t.model_dump() for t in body.history])
        except GeminiError as exc:
            raise HTTPException(502, str(exc)) from exc
        return result.model_dump()
