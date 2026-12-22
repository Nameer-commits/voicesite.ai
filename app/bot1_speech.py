"""Bot 1 - Speech to text + grammar cleanup.

Step A (transcription) happens either in the browser (Web Speech API) or on the
server with Whisper on Groq when GROQ_API_KEY is set.
Step B (cleanup) is an LLM call that fixes grammar and filler words.
"""
import os

import requests

from . import llm

CLEAN_SYSTEM = """You are Bot 1, the listening assistant of a website-building system.
You receive a raw speech transcript. Rewrite it as a clear, grammatically correct
request for a website builder.

Rules:
- Fix grammar, spelling, punctuation and speech-recognition mistakes.
- Remove filler words ("um", "like", "you know") and false starts.
- If the speaker corrects themselves, keep only the final version.
- Keep the speaker's meaning. Do NOT add features, pages, colours or ideas they did not mention.
- If the speech is not in English, translate it into English.
- If the speaker is giving feedback on an existing website, phrase it as a change request.
- Output ONLY the cleaned request as plain text. No quotes, no preamble."""


def clean_transcript(raw: str, requirements: list[str] | None = None) -> str:
    context = ""
    if requirements:
        context = (
            "A website already exists. Requirements so far:\n- "
            + "\n- ".join(requirements)
            + "\n\nThe transcript below is the user's feedback on it.\n\n"
        )
    return llm.ask(CLEAN_SYSTEM, f"{context}Raw transcript:\n{raw}", max_tokens=800)


def _stt_key() -> str | None:
    return os.getenv("STT_API_KEY") or os.getenv("GROQ_API_KEY")


def whisper_available() -> bool:
    return bool(_stt_key())


def transcribe_audio(data: bytes, filename: str, content_type: str) -> str:
    """Server-side speech-to-text through Whisper on Groq."""
    resp = requests.post(
        f"{os.getenv('STT_BASE_URL', llm.DEFAULT_BASE_URL).rstrip('/')}/audio/transcriptions",
        headers={"Authorization": f"Bearer {_stt_key()}"},
        files={"file": (filename, data, content_type)},
        data={"model": os.getenv("WHISPER_MODEL", "whisper-large-v3")},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["text"].strip()
