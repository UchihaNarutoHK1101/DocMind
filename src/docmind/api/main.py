"""FastAPI app."""

from fastapi import FastAPI

app = FastAPI(title="DocMind")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# TODO: include routers from docmind.api.routes
