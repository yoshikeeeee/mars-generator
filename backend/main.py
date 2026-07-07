import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from google.genai.errors import APIError

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"

GEMINI_MODEL = "gemini-2.5-flash-image"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

MARS_PROMPT = (
    "この人物を火星表面に立っているように自然に合成してください。"
    "宇宙服なしで、赤い岩肌、砂埃の舞うオレンジがかった空、"
    "遠くに小さく地球が見える構図で、写実的でリアルな仕上がりにしてください。"
)

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10MB

app = FastAPI(title="火星着陸ジェネレーター")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client
    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="サーバーに GEMINI_API_KEY が設定されていません。環境変数を設定してからサーバーを再起動してください。",
        )
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


@app.post("/api/generate")
async def generate_mars_landing(file: UploadFile = File(...)) -> Response:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail="対応していない画像形式です。JPEG・PNG・WebP のいずれかをアップロードしてください。",
        )

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="画像データが空です。もう一度アップロードしてください。")
    if len(image_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="画像サイズが大きすぎます。10MB以下の画像を使用してください。")

    client = get_client()

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[
                MARS_PROMPT,
                types.Part.from_bytes(data=image_bytes, mime_type=file.content_type),
            ],
        )
    except APIError as e:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini API の呼び出しに失敗しました: {e.message}",
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"画像生成中に予期しないエラーが発生しました: {e}",
        ) from e

    candidates = response.candidates or []
    if not candidates or not candidates[0].content or not candidates[0].content.parts:
        raise HTTPException(
            status_code=502,
            detail="Gemini から画像が返されませんでした。内容がポリシーに抵触した可能性があります。別の写真でお試しください。",
        )

    for part in candidates[0].content.parts:
        inline_data = getattr(part, "inline_data", None)
        if inline_data is not None and inline_data.data:
            return Response(content=inline_data.data, media_type=inline_data.mime_type or "image/png")

    text_parts = [part.text for part in candidates[0].content.parts if getattr(part, "text", None)]
    detail = "Gemini から画像が生成されませんでした。"
    if text_parts:
        detail += " モデルの応答: " + " ".join(text_parts)
    raise HTTPException(status_code=502, detail=detail)


app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
