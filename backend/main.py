import io
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from google.genai.errors import APIError
from PIL import Image

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("space_landing_generator")

# 実行時のカレントディレクトリに依存しないよう、常にこのファイルの場所を基準にした絶対パスを使う
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = Path(BASE_DIR).parent / "frontend"
EMBLEM_PATH = os.path.join(BASE_DIR, "assets", "emblem.png")

GEMINI_MODEL = "gemini-2.5-flash-image"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

# 全テーマ共通: 人物を全員そのまま保った上で背景に合成する指示
COMMON_PROMPT = (
    "元画像に写っている人物は全員、人数を変えずに、"
    "それぞれの体型・服装・髪型をできる限り保ったまま、自然に背景に合成してください。"
    "宇宙服などは着せず、写実的でリアルな仕上がりにしてください。"
)

# 合成の「浮いて見える」「切り抜き感」を軽減するためのリアリズム指示(全テーマ共通)
# 注意: 「リムライト」「輪郭の発光」といった表現はここには含めない。
# 終末世界の赤いリムライトはこの共通プロンプトではなく armageddon テーマ自身の
# 背景描写にのみ記述し、他テーマ(特に火星)に意図せず輪郭発光が漏れ出さないようにする。
REALISM_PROMPT = (
    "人物の肌や服の色味には、背景の環境光の色温度をごく自然に、さりげなく反映させてください"
    "(月面なら青白い光、火星なら柔らかいオレンジがかった光、銀河なら幻想的な星明かりなど)。"
    "髪の生え際や肩のラインなど人物の輪郭が背景に対してくっきりしすぎて浮いて見えないよう、"
    "被写界深度によるごくわずかなボケや空気の透明感を活かして、輪郭を背景に自然に"
    "溶け込ませてください。"
    "足元だけでなく、脛や裾のあたりにも地面の砂埃や岩の粒子が薄くかかるようにし、"
    "地面と一体化して見えるような接地感や影を表現してください。"
    "切り抜いてはめ込んだような硬い輪郭は避け、一枚の写真として撮影されたかのような"
    "自然な繋がりのある、フォトリアリスティックな仕上がりにしてください。合成写真に見えないようにしてください。"
)

STYLE_PROMPT = "SF映画のワンシーンのような、迫力ある劇的な構図で仕上げてください。"

# 火星テーマ: 砂嵐演出が顔にまで乗ってしまう問題への強い念押し指示。
# プロンプトの冒頭・背景描写中・末尾の3箇所に配置し、指示が埋もれないようにする。
FACE_CLARITY_PROMPT = (
    "人物の顔・肌・目・髪には、いかなる砂埃、ノイズ、粒子効果、テクスチャも一切加えないこと。"
    "顔の肌は滑らかでクリアなポートレート写真のような鮮明さを保つこと。"
    "砂埃・霧・アトモスフィアの効果は、人物の首から下の服や、人物より奥の背景・地面にのみ適用すること。"
    "顔だけは常にくっきりとシャープでノイズのない状態を維持すること。"
)

THEMES = {
    "mars": {
        "label": "火星 (Mars)",
        "background": (
            "背景は火星の地表です。赤褐色の岩肌が広がる荒野と、"
            "砂埃が風に舞うオレンジがかった空を描いてください。"
            "(この砂埃・砂嵐の効果は人物より奥の背景・地面にのみ適用し、"
            "人物の顔や肌には絶対にかからないようにしてください。)"
            "近くから中景にはNASAのPerseverance探査機を思わせる火星探査ローバーを配置し、"
            "さらに遠景には宇宙船または着陸船のシルエットをうっすらと配置してください。"
            "地平線には小さく地球が見え、砂埃の質感や岩肌の凹凸をリアルに表現してください。"
            "(ここでも同様に、砂埃の質感は地面や岩肌にのみ表現し、人物の顔や肌には"
            "一切乗せないでください。)"
            f"{FACE_CLARITY_PROMPT}"
            "まるでポートレート撮影のように、顔面だけは常にくっきりと鮮明に写った"
            "1枚の写真のような仕上がりを目指してください。"
            "また、人物の輪郭が光って見えるような発光エフェクトやオーラ、リムライトは"
            "絶対に作らないでください。輪郭は光らせず、あくまで自然な質感のままにしてください。"
        ),
        "face_clarity": FACE_CLARITY_PROMPT,
    },
    "moon": {
        "label": "月面 (Moon)",
        "background": (
            "背景は月面です。クレーターだらけのグレーの岩石地形が広がり、"
            "大気のない漆黒の宇宙が空を覆っています。"
            "空には青く輝く地球と満天の星々、うっすらと見える銀河を描いてください。"
        ),
    },
    "galaxy": {
        "label": "銀河 (Galaxy)",
        "background": (
            "背景は深宇宙・銀河です。満点の星空と、ピンクや紫、青が入り混じった"
            "色鮮やかな星雲(ネビュラ)が広がり、いくつかの惑星のシルエットが"
            "遠くに浮かぶ幻想的な構図にしてください。"
        ),
    },
    "armageddon": {
        "label": "終末世界 (Armageddon)",
        "background": (
            "背景は隕石が降り注ぐ終末的な世界です。空からは燃え盛る隕石群が降り注ぎ、"
            "遠くで爆発と衝撃波が起きています。赤黒く染まった劇的な空の下、"
            "荒廃し瓦礫が散らばる大地が広がる構図にしてください。"
            "炎や爆発の光が、人物の顔・肩・髪の輪郭に赤いリムライトとしてくっきりと"
            "映り込むように描写してください。"
        ),
    },
}
DEFAULT_THEME = "mars"


def build_prompt(theme_key: str) -> str:
    theme = THEMES[theme_key]
    parts = [COMMON_PROMPT, REALISM_PROMPT, theme["background"], STYLE_PROMPT]

    face_clarity = theme.get("face_clarity")
    if face_clarity:
        # 顔の鮮明さに関する指示を冒頭と末尾にも重ねて配置し、途中の説明に埋もれて
        # 無視されないよう繰り返し念押しする。
        parts = [f"最重要指示: {face_clarity}", *parts, f"再確認: {face_clarity}"]

    return "\n".join(parts)


ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10MB

EMBLEM_WIDTH_RATIO = 0.15  # 生成画像の横幅に対するエンブレムの比率
EMBLEM_MARGIN_PX = 20

app = FastAPI(title="宇宙着陸ジェネレーター")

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


def composite_emblem(image_bytes: bytes) -> bytes:
    """生成画像の右下に emblem.png をアルファ合成する(AIを介さず毎回同じ位置に配置)。

    合成に失敗しても生成自体は失敗させたくないため、ここでは例外を送出せず、
    失敗時はログを出力したうえで元画像をそのまま返す。
    """
    if not os.path.exists(EMBLEM_PATH):
        logger.error("エンブレム合成: 失敗 (エンブレム画像が見つかりません: %s)", EMBLEM_PATH)
        return image_bytes

    try:
        base = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
        emblem = Image.open(EMBLEM_PATH).convert("RGBA")

        emblem_width = max(1, round(base.width * EMBLEM_WIDTH_RATIO))
        emblem_height = max(1, round(emblem.height * (emblem_width / emblem.width)))
        emblem = emblem.resize((emblem_width, emblem_height), Image.LANCZOS)

        x = max(0, base.width - emblem_width - EMBLEM_MARGIN_PX)
        y = max(0, base.height - emblem_height - EMBLEM_MARGIN_PX)
        # 第三引数にRGBA画像自身を渡すことで、そのアルファチャンネルを透過マスクとして使う
        base.paste(emblem, (x, y), emblem)

        output = io.BytesIO()
        base.save(output, format="PNG")
        logger.info(
            "エンブレム合成: 成功 (path=%s, size=%dx%d, position=(%d,%d))",
            EMBLEM_PATH, emblem_width, emblem_height, x, y,
        )
        return output.getvalue()
    except Exception:
        logger.error("エンブレム合成: 失敗 (合成処理中に例外が発生しました)", exc_info=True)
        return image_bytes


@app.post("/api/generate")
async def generate_space_landing(
    file: UploadFile = File(...),
    theme: str = Form(DEFAULT_THEME),
) -> Response:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail="対応していない画像形式です。JPEG・PNG・WebP のいずれかをアップロードしてください。",
        )

    if theme not in THEMES:
        raise HTTPException(
            status_code=400,
            detail=f"不明な背景テーマです。次のいずれかを指定してください: {', '.join(THEMES)}",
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
                build_prompt(theme),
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
            final_image = composite_emblem(inline_data.data)
            return Response(content=final_image, media_type="image/png")

    text_parts = [part.text for part in candidates[0].content.parts if getattr(part, "text", None)]
    detail = "Gemini から画像が生成されませんでした。"
    if text_parts:
        detail += " モデルの応答: " + " ".join(text_parts)
    raise HTTPException(status_code=502, detail=detail)


app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
