import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)  # the .env file wins over stale system environment variables

from fastapi import FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.responses import FileResponse, StreamingResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from . import bot1_speech, deploy, llm, pipeline, store  # noqa: E402

app = FastAPI(title="Voicesite")
STATIC = Path(__file__).resolve().parent.parent / "static"
app.mount("/sites", StaticFiles(directory=store.data_dir() / "sites"), name="sites")


class CleanIn(BaseModel):
    session_id: str
    transcript: str


class BuildIn(BaseModel):
    session_id: str
    prompt: str


class DeployIn(BaseModel):
    session_id: str
    version: int


class RollbackIn(BaseModel):
    session_id: str
    version: int


def _session(sid: str) -> dict:
    try:
        return store.load(sid)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Session not found. Reload the page to start a new one.")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    ok, message = llm.check_key()
    n_ok, n_message = deploy.check_token() if deploy.netlify_available() else (False, "")
    return {
        "netlify_ok": n_ok,
        "netlify_message": n_message,
        "whisper": bot1_speech.whisper_available(),
        "netlify": deploy.netlify_available(),
        "model": llm.model(),
        "key_ok": ok,
        "key_message": message,
    }


@app.post("/api/session")
def create_session():
    return store.new_session()


@app.get("/api/session/{sid}")
def get_session(sid: str):
    return _session(sid)


@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...)):
    if not bot1_speech.whisper_available():
        raise HTTPException(501, "Set GROQ_API_KEY to enable server-side transcription.")
    data = await file.read()
    try:
        text = bot1_speech.transcribe_audio(data, file.filename or "audio.webm", file.content_type or "audio/webm")
    except Exception as exc:
        raise HTTPException(502, f"Transcription failed: {exc}")
    return {"text": text}


@app.post("/api/clean")
def clean(body: CleanIn):
    state = _session(body.session_id)
    if not body.transcript.strip():
        raise HTTPException(400, "Empty transcript")
    try:
        cleaned = bot1_speech.clean_transcript(body.transcript, state["requirements"])
    except Exception as exc:
        raise HTTPException(502, f"Cleanup failed: {exc}")
    return {"clean": cleaned}


@app.post("/api/build")
def build(body: BuildIn):
    state = _session(body.session_id)
    prompt = body.prompt.strip()
    if not prompt:
        raise HTTPException(400, "Empty prompt")

    def stream():
        try:
            for event in pipeline.run_build(state, prompt):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'text': str(exc)})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/rollback")
def rollback(body: RollbackIn):
    state = _session(body.session_id)
    try:
        return pipeline.rollback(state, body.version)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc))


@app.post("/api/deploy")
def deploy_version(body: DeployIn):
    state = _session(body.session_id)
    try:
        return pipeline.publish(state, body.version)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc))
    except deploy.NetlifyError as exc:
        raise HTTPException(502, str(exc))
