# 宇宙着陸ジェネレーター

自分の写真をアップロードすると、Gemini画像編集モデル(`gemini-2.5-flash-image` / 通称 Nano Banana)が
火星・月面・銀河・終末世界のいずれかの背景に自然合成してくれるWebアプリです。
元画像に複数人が写っている場合も、全員の人数・体型・服装・髪型を保ったまま合成するようプロンプトで指示しています。
生成後の画像には、`backend/assets/emblem.png` が右下に自動合成されます(AIを介さずPillowで確実に同じ位置へ配置)。

- バックエンド: Python (FastAPI)
- フロントエンド: HTML / CSS / JavaScript(フレームワーク不要)

## ディレクトリ構成

```
火星/
├── backend/
│   ├── main.py            # FastAPI アプリ本体
│   ├── requirements.txt
│   ├── .env.example
│   └── assets/
│       └── emblem.png     # 生成画像の右下に合成されるエンブレム(背景透過PNG)
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
└── README.md
```

## セットアップ

### 1. Python仮想環境の作成(任意)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
```

### 2. 依存パッケージのインストール

```bash
pip install -r requirements.txt
```

### 3. 環境変数の設定

`backend/.env.example` をコピーして `backend/.env` を作成し、Gemini APIキーを設定します。
APIキーは [Google AI Studio](https://aistudio.google.com/apikey) から取得できます。

```bash
cp .env.example .env
```

`.env` の中身:

```
GEMINI_API_KEY=あなたのAPIキー
```

### 4. サーバーの起動

`backend` ディレクトリで以下を実行します。

```bash
uvicorn main:app --reload --port 8000
```

起動後、ブラウザで [http://localhost:8000](http://localhost:8000) を開くとアプリが表示されます
(FastAPIが `frontend/` を静的ファイルとして配信します)。

## 使い方

1. 「クリックまたはドラッグ&ドロップで写真を選択」から自分の写真をアップロード(複数人が写っていてもOK)
2. アップロードした画像がプレビュー表示される
3. 背景テーマ(火星 / 月面 / 銀河 / 終末世界)をカードから選択
4. 「宇宙へ向かう」ボタンを押す
5. しばらく待つと、選択したテーマの背景に合成された画像(右下にエンブレム付き)が表示される
6. 「画像をダウンロード」ボタンから結果を保存できる

## エラーハンドリングについて

- APIキー未設定、Gemini APIの呼び出し失敗、画像未生成(ポリシー抵触など)、
  非対応の画像形式・サイズ超過などのケースで、画面下部にわかりやすいエラーメッセージを表示します。
