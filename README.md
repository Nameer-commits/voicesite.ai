# Voicesite: voice-driven multi-bot website builder

Speak a website into existence. Three bots work together and loop until you are satisfied.

```
Voice -> Bot 1 (speech + grammar cleanup) -> you confirm the text
      -> Bot 2 (plan, then code) <-> Bot 3 (auditor checks every stage)
      -> preview / Netlify URL -> "What would you like to improve?" -> back to Bot 1
```

| Bot | File | Job |
|---|---|---|
| 1 | `app/bot1_speech.py` | Transcribes speech (browser or Whisper), then fixes grammar and filler words |
| 2 | `app/bot2_builder.py` | Writes a plan, then the HTML/CSS/JS. Later rounds edit the existing code |
| 3 | `app/bot3_auditor.py` | Turns your request into a checklist, then verifies the plan and the code against it |
| - | `app/pipeline.py` | Orchestrator: plan <-> audit, code <-> audit (max `MAX_RETRIES`), save version, deploy |

The auditor sees only your requirements and the builder's output, never the builder's reasoning, so it cannot simply agree with it.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # add your GROQ_API_KEY
uvicorn app.main:app --reload
```
Open http://localhost:8000 in **Chrome or Edge** (they have built-in speech recognition).

## Keys
- `GROQ_API_KEY` (required): used for all three bots and for Whisper transcription (works in any browser with a mic).
- Change `LLM_MODEL` to try another Groq model. `LLM_BASE_URL` also lets you point at any OpenAI-compatible API.
- `NETLIFY_TOKEN` (optional): every version is deployed to a live public URL. Without it you get a local preview at `/sites/<session>/v<n>/`.

## Better-looking sites: the design kit
Every site automatically gets `assets/base.css` and `assets/base.js` (see `app/assets.py`): design tokens, responsive navbar, hero, cards, buttons, forms, modals, toasts, a hash router, a localStorage helper and generated product art. The model only writes the site-specific parts, so sites look consistent and polished and use far fewer tokens. The planner picks a design direction (palette, font pair, layout), and the auditor runs free automatic checks (missing ids, undefined button handlers, unbalanced JavaScript, missing viewport tag, cut-off files) before any AI review.

## Hosting on Netlify
Set `NETLIFY_TOKEN` (personal access token from app.netlify.com/user/applications). The app creates one Netlify site per session named after your project, deploys each version as a zip, waits until Netlify reports it ready, and checks the URL loads. The token is validated at startup (see the first lines of Bot activity). If a publish fails, the log says why and the **Publish to Netlify** button retries it. Each version also keeps its own permanent Netlify permalink.

## Free-tier limits (Groq)
Groq's free tier caps `openai/gpt-oss-120b` at 8,000 tokens per minute (and a daily total). The app works inside that:
- It tracks tokens per minute, shrinks each request to fit, and waits when the budget is used up. Builds take a few minutes; the server console prints `[token limit] waiting...`.
- First builds are compact (one `index.html`, about 300 lines). Later rounds send small SEARCH/REPLACE patches instead of rewriting the site.
- Set `TPM_LIMIT=0` if you are on a paid plan or another provider, which allows bigger multi-file sites.
- Another OpenAI-compatible provider works too: set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` (speech-to-text keeps using `GROQ_API_KEY`).

## Features
- Transcript confirmation ("Did I hear you correctly?") before anything is built
- Live view of the builder and auditor reviewing each other, with the requirement checklist
- Version history and one-click restore
- The system asks "What would you like to improve?" (spoken and on screen) after each build
- Urdu, Hindi, Arabic and other speech languages; Bot 1 translates to English for the builder

## Test without an API key
`python tests/test_pipeline.py` stubs the LLM and checks the retry loop, versioning, edits and rollback.

## Notes
- A first build uses roughly 20,000 to 40,000 tokens, so the free daily quota covers only a handful of builds. Lower `MAX_RETRIES` to save tokens.
- If the auditor still rejects after the retry limit, the best version is shipped and flagged "audit has open issues".
- Sessions and generated sites are stored under `data/`.
