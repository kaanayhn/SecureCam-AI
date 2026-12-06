from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import BackendSettings, ai_enabled


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not ai_enabled():
        yield
        return

    from app.security.runtime import open_runtime

    async with open_runtime(BackendSettings.from_env()) as (runtime, _):
        app.state.ai_runtime = runtime
        try:
            runtime.start()
            yield
        finally:
            del app.state.ai_runtime


app = FastAPI(title="SecureCam AI", lifespan=lifespan)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "securecam-ai"}
