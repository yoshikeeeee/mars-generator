# 火星着陸ジェネレーター

自分の写真をアップロードすると、Gemini画像編集モデル(`gemini-2.5-flash-image` / 通称 Nano Banana)が
火星表面に立っているように自然合成してくれるWebアプリです。

- バックエンド: Python (FastAPI)
- フロントエンド: HTML / CSS / JavaScript(フレームワーク不要)

## ディレクトリ構成

```
火星/
├── backend/
│   ├── main.py            # FastAPI アプリ本体
│   ├── requirements.txt
│   └── .env.example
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

1. 「クリックまたはドラッグ&ドロップで写真を選択」から自分の写真をアップロード
2. アップロードした画像がプレビュー表示される
3. 「火星に降り立つ」ボタンを押す
4. しばらく待つと、火星表面に合成された画像が表示される
5. 「画像をダウンロード」ボタンから結果を保存できる

## エラーハンドリングについて

- APIキー未設定、Gemini APIの呼び出し失敗、画像未生成(ポリシー抵触など)、
  非対応の画像形式・サイズ超過などのケースで、画面下部にわかりやすいエラーメッセージを表示します。
