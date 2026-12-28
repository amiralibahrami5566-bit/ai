from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import get_settings


settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.app_env.lower() == "production" and not settings.ai_access_token:
        raise RuntimeError("AI_ACCESS_TOKEN must be set in production.")
    yield


app = FastAPI(
    title="AI Assistant API",
    description="Private Persian-first AI assistant backend.",
    version="0.2.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="static"), name="static")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)


class ChatResponse(BaseModel):
    reply: str
    model: str


async def verify_access(authorization: str | None = Header(default=None)) -> None:
    if not settings.ai_access_token:
        if settings.app_env.lower() == "production":
            raise HTTPException(status_code=503, detail="Private access is not configured.")
        return

    expected = f"Bearer {settings.ai_access_token}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="دسترسی مجاز نیست.")


@app.get("/")
async def home():
    return FileResponse("static/index.html")


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "app": "AI",
        "model_configured": bool(settings.ai_model_base_url and settings.ai_model_name),
    }


@app.get("/api/model-status", dependencies=[Depends(verify_access)])
async def model_status():
    """Check whether the configured OpenAI-compatible model server is reachable."""
    base_url = settings.ai_model_base_url.rstrip("/")
    if not base_url:
        return {"connected": False, "detail": "آدرس موتور مدل تنظیم نشده است."}

    headers = {}
    if settings.ai_model_api_key:
        headers["Authorization"] = f"Bearer {settings.ai_model_api_key}"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{base_url}/models", headers=headers)
            response.raise_for_status()
            data = response.json()
        models = data.get("data", []) if isinstance(data, dict) else []
        model_ids = [
            item.get("id")
            for item in models
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ]
        return {
            "connected": bool(model_ids),
            "configured_model": settings.ai_model_name,
            "available_models": model_ids,
            "detail": "اتصال به سرور مدل برقرار است." if model_ids else "سرور پاسخ داد، اما فهرست مدل‌ها خالی است.",
        }
    except httpx.ConnectError:
        return {"connected": False, "detail": "سرور مدل در دسترس نیست؛ آدرس و روشن‌بودن آن را بررسی کن."}
    except httpx.TimeoutException:
        return {"connected": False, "detail": "بررسی سرور مدل بیش از زمان مجاز طول کشید."}
    except (httpx.HTTPStatusError, ValueError):
        return {"connected": False, "detail": "پاسخ سرور مدل معتبر نبود یا دسترسی رد شد."}


@app.post("/api/chat", response_model=ChatResponse, dependencies=[Depends(verify_access)])
async def chat(payload: ChatRequest):
    base_url = settings.ai_model_base_url.rstrip("/")
    if not base_url:
        raise HTTPException(status_code=503, detail="هنوز موتور مدل زبانی تنظیم نشده است.")

    headers = {"Content-Type": "application/json"}
    if settings.ai_model_api_key:
        headers["Authorization"] = f"Bearer {settings.ai_model_api_key}"

    request_body = {
        "model": settings.ai_model_name,
        "messages": [
            {
                "role": "system",
                "content": (
                    "تو دستیار هوشمند پروژه AI هستی. به‌صورت پیش‌فرض فارسی روان، ساده و روشن "
                    "پاسخ بده. اگر کاربر فارسی نوشت، فارسی جواب بده. در برنامه‌نویسی دقیق باش؛ "
                    "اگر چیزی را نمی‌دانی، صادقانه بگو. بدون ابزار اجرا ادعا نکن کدی را آزمایش کرده‌ای."
                ),
            },
            {"role": "user", "content": payload.message},
        ],
        "temperature": settings.ai_temperature,
        "max_tokens": settings.ai_max_tokens,
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(timeout=settings.ai_request_timeout_seconds) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                json=request_body,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()
            reply = data["choices"][0]["message"]["content"]
            if not isinstance(reply, str) or not reply.strip():
                raise ValueError("Empty model response")
            return ChatResponse(reply=reply.strip(), model=settings.ai_model_name)
    except httpx.ConnectError as exc:
        raise HTTPException(
            status_code=503,
            detail="موتور مدل در دسترس نیست. ابتدا سرور مدل را اجرا یا آدرس آن را تنظیم کن.",
        ) from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="پاسخ‌گویی مدل بیش از زمان مجاز طول کشید.") from exc
    except (httpx.HTTPStatusError, KeyError, IndexError, ValueError) as exc:
        raise HTTPException(
            status_code=502,
            detail="پاسخ موتور مدل معتبر نبود؛ تنظیمات اتصال را بررسی کن.",
        ) from exc
