# 暮らしの処方箋

生活中遇到的困難與解決方法的日文部落格。每篇文章最下方有理解度測驗（單選題，只在前端作答，不儲存結果）。

- Django 5.2 + SQLite
- 文章用 Markdown 撰寫，可上傳封面圖
- 後台可複製文章網址、下載 QR code

## 本機啟動（Docker）

```bash
cp .env.example .env
docker compose up --build
```

打開 http://localhost:8000 。資料庫和上傳的圖片存在 Docker volume `data`（容器內的 `/data`），重建容器不會消失。

```bash
# 建立後台帳號 → http://localhost:8000/admin/
docker compose exec web python manage.py createsuperuser

# 建立一篇日文範例文章（含 3 題測驗）→ /p/sample/
docker compose exec web python manage.py seed_sample

# 執行測試
docker compose exec web python manage.py test
```

## 用 GitHub Codespaces 展示

1. 在 GitHub 的 repo 頁面按 **Code → Codespaces → Create codespace on master**
2. 等它建好（第一次約 2–3 分鐘，會自動安裝套件、建立資料庫和範例文章），瀏覽器會自動打開網站
3. 要讓別人也能看：VS Code 下方的 **PORTS** 分頁 → 8000 按右鍵 → **Port Visibility → Public**，再把網址傳給對方
4. 要用後台：在 Codespace 的終端機執行 `python manage.py createsuperuser`

注意：Codespace 閒置約 30 分鐘會自動停止，網址也會跟著失效；資料只存在這個 Codespace 裡。Codespaces 有每月免費額度，用完記得在 https://github.com/codespaces 停止或刪除。

## 不用 Docker

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

## 寫文章

1. 後台 → 記事 → 追加。輸入タイトル後スラッグ會自動填入（可以是日文），並選擇カテゴリ（必填）和「対象」（本人／保護者／友だち・同級生／先生，可複選）。分類和對象都能在後台新增或修改
2. 狀態選「公開」並儲存後，文章就會出現在首頁。公開日時留空時，會自動填入儲存當下的時間；填未來的時間則等到那時才會公開
3. 在文章編輯頁下方新增「問題」，再點各題的「変更」連結編輯選項（至少 2 個，正解剛好 1 個）
4. 編輯頁最下方的「共有」區塊有網址和 QR code

## 設定（環境變數）

| 變數 | 說明 | 預設 |
|---|---|---|
| `SECRET_KEY` | Django secret key | `dev-insecure` |
| `DEBUG` | `1` / `0` | `1` |
| `ALLOWED_HOSTS` | 逗號分隔 | `localhost,127.0.0.1` |
| `SITE_URL` | 分享連結、QR code 和 OG 用的網址，不要加結尾 `/` | `http://localhost:8000` |
| `CSRF_TRUSTED_ORIGINS` | 逗號分隔，例如 `https://*.app.github.dev`（透過 HTTPS 網域使用後台時需要） | 空 |
| `DATA_DIR` | SQLite 與上傳檔的目錄 | 專案根目錄（Docker 內是 `/data`） |

設計與實作計畫在 `docs/superpowers/`。
