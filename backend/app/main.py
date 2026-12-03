"""FastAPI application entry point.

Run locally (from the backend/ folder):
    uvicorn app.main:app --reload
"""

from fastapi import FastAPI

app = FastAPI(
    title="AnswerReady API",
    version="0.1.0",
    description="Checks how ready a website is for AI answer engines.",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Tell the hosting platform (and us) that the server is up."""
    return {"status": "ok"}
