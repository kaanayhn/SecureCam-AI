from fastapi import FastAPI

app = FastAPI(title="SecureCam AI")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "securecam-ai"}
