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

## 公開到 PythonAnywhere（有後台、存檔即上線）

步驟見 [docs/deploy-pythonanywhere.md](docs/deploy-pythonanywhere.md)。

## 公開到 Cloudflare Pages（靜態網站）

公開的網站是**靜態檔案**：文章照樣在本機後台寫，再用一個指令把整個網站輸出到 `dist/`，push 後 Cloudflare Pages 會自動部署。公開網站上沒有後台；搜尋改在瀏覽器裡執行。

### 第一次設定
1. 登入 https://dash.cloudflare.com → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**
2. 授權 Cloudflare 讀取 GitHub，選擇 `joey94116/blog`
3. Build settings：
   - Production branch：`master`
   - Framework preset：**None**
   - Build command：**留空**
   - Build output directory：`dist`
4. **Save and Deploy**。完成後會得到網址，例如 `https://blog-xxx.pages.dev`
5. 把這個網址寫進 `.env`：`PUBLIC_SITE_URL=https://blog-xxx.pages.dev`，然後執行一次下面的「更新網站」，讓分享連結、QR code 和 IG 預覽都指向正確的網址

### 更新網站（每次寫完文章後）
```bash
scripts/publish.sh            # 讀取 .env 的 PUBLIC_SITE_URL
# 或：scripts/publish.sh https://blog-xxx.pages.dev
```
它會在 Docker 裡執行 `export_site`、commit `dist/` 並 push；Cloudflare 約一分鐘內就會更新。草稿不會被輸出。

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
5. 多語言：每個文字欄位都有「[ja] / [ko] / [zh-hant]」三格，至少填一種語言即可。空著的語言會依 日文 → 中文 → 韓文 的順序顯示第一個有內容的版本
6. 自動翻譯：用一種語言寫完後按「Translate」，會先存檔，再用 Gemini 翻譯（Translate saves first, then **replaces** the other two languages with a translation of the language selected in the admin language bar, quiz included）。翻完用「Preview」的連結（`/p/<slug>/?lang=ko`）分別預覽，確認後再改成「Published」。需要在 `.env` 設定 `GEMINI_API_KEY`（Docker 改完要 `docker compose up -d --force-recreate`）

## 多語言（介面文字）

右上角的語言選單會把選擇存在 cookie（`django_language`），網址不變。介面上的固定文字寫在 `locale/<語言>/LC_MESSAGES/django.po`，改完要編譯成 `.mo`（`.mo` 有進 git，伺服器上不需要再編譯）：

```bash
python manage.py makemessages -l ko -l zh_Hant --ignore=.venv   # 新增 {% translate %} 後更新 .po
python manage.py compilemessages --ignore=.venv                  # 需要 gettext（apt install gettext）
```

## 設定（環境變數）

| 變數 | 說明 | 預設 |
|---|---|---|
| `SECRET_KEY` | Django secret key | `dev-insecure` |
| `DEBUG` | `1` / `0` | `1` |
| `ALLOWED_HOSTS` | 逗號分隔 | `localhost,127.0.0.1` |
| `SITE_URL` | 分享連結、QR code 和 OG 用的網址，不要加結尾 `/` | `http://localhost:8000` |
| `PUBLIC_SITE_URL` | 只給 `scripts/publish.sh` 用：Cloudflare Pages 的網址 | 空 |
| `CSRF_TRUSTED_ORIGINS` | 逗號分隔，例如 `https://*.app.github.dev`（透過 HTTPS 網域使用後台時需要） | 空 |
| `DATA_DIR` | SQLite 與上傳檔的目錄 | 專案根目錄（Docker 內是 `/data`） |

設計與實作計畫在 `docs/superpowers/`。
