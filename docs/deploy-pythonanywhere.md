# 部署到 PythonAnywhere（免費方案）

完成後網址是 `https://<你的帳號>.pythonanywhere.com`，後台在 `/admin/`，存檔後文章立刻上線。

## 0. 在本機打包文章和圖片（要搬既有內容才需要）

```bash
scripts/pack_content.sh          # 產生 content.tar.gz（文章、分類、對象、測驗、封面圖）
```

管理員帳號不會被打包，到伺服器上再建立。

## 1. 註冊帳號

到 https://www.pythonanywhere.com/ → **Pricing & signup** → **Create a Beginner account**（免費）。帳號名稱就是網址的一部分。

## 2. 用 GitHub token 下載程式碼

repo 是 private，伺服器要用 token 才能下載：

1. GitHub → Settings → Developer settings → **Fine-grained tokens** → Generate new token
2. Repository access：**Only select repositories** → `blog`
3. Permissions：**Contents → Read-only**（不需要寫入）
4. 產生後先複製下來

在 PythonAnywhere 的 **Consoles → Bash** 執行（`<TOKEN>` 換成剛剛的 token）：

```bash
git clone https://joey94116:<TOKEN>@github.com/joey94116/blog.git ~/blog
cd ~/blog
git remote set-url origin https://github.com/joey94116/blog.git   # 不把 token 留在設定裡
```

## 3. 上傳內容並執行設定腳本

- 要搬既有內容：在 **Files** 分頁把 `content.tar.gz` 上傳到 `/home/<帳號>/`，然後：
  ```bash
  cd ~/blog && bash scripts/pythonanywhere_setup.sh ~/content.tar.gz
  ```
- 從空白開始：
  ```bash
  cd ~/blog && bash scripts/pythonanywhere_setup.sh
  ```

腳本會建立虛擬環境、安裝套件、產生 `.env.production`（`SECRET_KEY` 自動產生）、建立資料庫、收集靜態檔，最後印出下一步要填的路徑。

接著建立後台帳號：

```bash
cd ~/blog && set -a && source .env.production && set +a && .venv/bin/python manage.py createsuperuser
```

## 4. 建立 Web app

**Web** 分頁 → **Add a new web app** → Next → **Manual configuration** → 選和腳本相同的 Python 版本（腳本會用到的最新版，通常是 3.13 或 3.12）。

建立後在同一頁設定：

| 項目 | 值 |
|---|---|
| Source code | `/home/<帳號>/blog` |
| Working directory | `/home/<帳號>/blog` |
| Virtualenv | `/home/<帳號>/blog/.venv` |

**WSGI configuration file**：點那個連結打開檔案，**刪掉全部內容**，貼上 `deploy/pythonanywhere_wsgi.py` 的內容，存檔。

**Static files**（新增兩筆）：

| URL | Directory |
|---|---|
| `/static/` | `/home/<帳號>/blog/staticfiles` |
| `/media/` | `/home/<帳號>/blog-data/media` |

**Security**：把 **Force HTTPS** 打開。

最上面按綠色的 **Reload**，打開 `https://<帳號>.pythonanywhere.com` 確認。

## 之後更新程式碼

本機 `git push` 之後，在 PythonAnywhere 的 Bash：

```bash
cd ~/blog && git pull && bash scripts/pythonanywhere_setup.sh
```

再到 Web 分頁按 **Reload**。`git pull` 會再問一次帳密：使用者名稱 `joey94116`，密碼貼 token。

只是寫文章的話不用做這些：直接在 `https://<帳號>.pythonanywhere.com/admin/` 寫，存檔就上線。

## 開啟自動翻譯（Gemini）

後台文章編輯頁的「Save & translate from …」按鈕需要 Gemini API key：

1. 到 https://aistudio.google.com/apikey 建立 API key（免費方案即可）
2. 在 PythonAnywhere 的 Bash（把 `<KEY>` 換成剛剛的 key）：
   ```bash
   echo 'GEMINI_API_KEY=<KEY>' >> ~/blog/.env.production
   ```
3. Web 分頁按 **Reload**

想換模型時再加一行 `GEMINI_MODEL=...`（預設 `gemini-3.6-flash`）；主模型忙碌（503）時會自動重試，再改用 `GEMINI_FALLBACK_MODEL`（預設 `gemini-3.1-flash-lite`）。key 只放在伺服器的 `.env.production`，不要 commit。

## 免費方案的限制

- 每 **3 個月**要登入 PythonAnywhere 按一次「延長」，不然網站會被停用（會寄信提醒）
- 只有一個網站、512 MB 空間、每天有 CPU 時間上限；個人部落格夠用
- 不能用自己的網域

## 出問題時

Web 分頁下方有 **Error log** 和 **Server log**，網頁顯示錯誤時先看這裡。常見原因：
- `DisallowedHost`：`.env.production` 的 `ALLOWED_HOSTS` 和實際網址不同
- 樣式沒出來：Static files 的路徑打錯，或忘了按 Reload
- 封面圖不見：`/media/` 那筆 Static files 沒設
