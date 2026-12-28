"""FastAPI app."""

from fastapi import FastAPI

from docmind.api.routes import admin, auth, chat, documents

app = FastAPI(title="Veriscroll")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(admin.router)
