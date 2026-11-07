# 日文知識分享部落格：設計規格

- 日期：2026-11-06
- 狀態：待審閱

## 1. 目標與範圍

### 目的
分享「生活中遇到的困難與解決方法」的日文部落格。讀者主要從 Instagram 等社群的連結進入，以手機閱讀為主，通常只讀一篇就離開。每篇文章最下方有理解度測驗，讓讀者確認自己是否讀懂。

### 成功條件
- 從 IG 點連結進來能快速開啟，且 OG 預覽卡片（標題、摘要、封面）正確顯示
- 手機上的閱讀體驗舒適（字級、行高、行長都合適）
- 作者能在 Django 後台用 Markdown 撰寫文章、上傳封面，並取得文章連結與 QR code
- 文章有題目時，讀者可以完成單選測驗並看到結果
- 用 `docker compose up` 就能在本機啟動整個網站

### 這次不做（YAGNI）
- 讀者的登入、登出、註冊
- 儲存測驗結果或做統計
- 標籤、分類、搜尋、留言
- 正式部署（gunicorn、WhiteNoise、HTTPS 等之後再處理）
- 測驗的實際題目內容（這次只做骨架與一篇範例）
- 前端 JS 的自動化測試

### 使用者
- **作者**：只有一人，是網站擁有者，透過 Django admin 管理內容
- **讀者**：匿名、以手機為主、多從社群連結進入

## 2. 技術選型

- 後端：Django（最新穩定版）、Python 3.13
- 資料庫：SQLite
- 前端：Django template 伺服器端渲染，加上一支原生 JS（只用於測驗）
- Markdown：`markdown` 套件轉換，`nh3` 白名單消毒
- QR code：`qrcode[pil]`
- 圖片：`Pillow`
- 執行環境：Docker（只用於本機開發）

## 3. 專案結構

```
blog/
├── config/              # Django 專案設定（settings / urls / wsgi）
├── posts/               # 唯一的 app
│   ├── models.py
│   ├── admin.py
│   ├── views.py
│   ├── urls.py
│   ├── markdown.py      # Markdown 轉換與消毒（單一職責）
│   ├── qr.py            # QR code 產生（單一職責）
│   ├── templates/posts/
│   ├── static/posts/    # quiz.js、style.css、預設 OG 圖
│   └── tests/
├── templates/           # base.html、404.html
├── Dockerfile
├── compose.yaml
├── .dockerignore
├── .env.example
├── requirements.txt
└── manage.py
```

## 4. 資料模型

```python
class Post(models.Model):
    title        = CharField(max_length=120)
    slug         = SlugField(unique=True, allow_unicode=True)
    summary      = CharField(max_length=200)   # 首頁列表與 OG 描述
    body         = TextField()                 # Markdown 原文
    cover        = ImageField(upload_to="covers/", blank=True)
    status       = CharField(choices=[("draft", "下書き"), ("published", "公開")], default="draft")
    published_at = DateTimeField(null=True, blank=True)
    created_at   = DateTimeField(auto_now_add=True)
    updated_at   = DateTimeField(auto_now=True)

class Question(models.Model):
    post        = ForeignKey(Post, related_name="questions", on_delete=CASCADE)
    text        = CharField(max_length=300)
    explanation = TextField(blank=True)
    order       = PositiveIntegerField(default=0)   # Meta.ordering = ["order", "id"]

class Choice(models.Model):
    question   = ForeignKey(Question, related_name="choices", on_delete=CASCADE)
    text       = CharField(max_length=200)
    is_correct = BooleanField(default=False)
```

規則：
- 已發布的定義：`status == "published"` 且 `published_at <= now`，由 `Post.objects.published()` 這個 QuerySet 方法提供
- 從「下書き」改成「公開」時，如果 `published_at` 是空的，就自動填入當下時間
- 首頁依 `published_at` 由新到舊排序
- `Post.body_html`：用 `@cached_property` 回傳轉換並消毒後的 HTML，不另外存欄位
- 單選題的條件：每題至少 2 個選項，而且正確選項剛好 1 個。在 admin 的 `Choice` inline formset 的 `clean()` 裡驗證
- 文章被刪除時，題目與選項一起刪除（CASCADE）

### カテゴリ（2026-11-07 追加）
- `Category(name, slug, order)`，可在後台編輯；初始三個：学業 `study`、人間関係 `relationships`、生活 `life`
- `Post.category`：必填，每篇一個（`PROTECT`，有文章的分類不能直接刪除）；既有文章由 migration 歸到「生活」
- `/blog/`：分類標籤（すべて＋各分類），並依分類分段，每段顯示最新 3 篇和「もっと見る（N）」；沒有文章的分類不顯示
- `/blog/c/<slug>/`：該分類全部文章，有分頁；搜尋（`?q=`）跨分類、單一列表
- 側邊欄「ブログ」下列出各分類和已發布篇數；卡片和文章頁顯示分類標籤

### 対象（立場）與首頁入口（2026-11-07 追加）
- `Audience(name, slug, tagline, order)`：本人 `self`、保護者 `parents`、友だち・同級生 `friends`、先生 `teachers`，可在後台編輯
- `Post.audiences`：多對多，可勾選多個或不選；既有文章由 migration 設為「本人」
- 首頁：EIEI banner → 「暮らしの処方箋を知る」入口 → 「あなたはどの立場ですか？」四格（名稱、ひとこと、篇數、各分類連結）；入口設計參考 kokuyo.com 的分流方式（只參考資訊架構）
- `/for/<slug>/`：該立場的文章，可用 `?category=<slug>` 再依分類篩選，有分頁
- `/about/`：暮らしの処方箋を知る（ご挨拶／このサイトについて／運営者，文字先寫在 template）
- 卡片和文章頁顯示立場標籤（外框樣式，和實心的分類標籤區分）

## 5. 網址與頁面

| 路徑 | View | 說明 |
|---|---|---|
| `/` | `post_list` | 已發布的文章，每頁 10 篇，`?page=N` 分頁 |
| `/p/<slug>/` | `post_detail` | 文章與測驗 |
| `/p/<slug>/qr.png` | `post_qr` | 文章網址的 QR code（PNG） |
| `/admin/` | Django admin | |
| `/media/...` | 開發用的靜態檔路由 | 封面圖（`DEBUG` 開啟時才提供） |

- 草稿或不存在的 slug 一律回 404
- 已登入的 staff 可以在 `post_detail` 預覽草稿，頁面上方會顯示「下書きプレビュー」提示
- QR code 只提供已發布的文章（staff 例外），網址是 `SITE_URL` 加 `post.get_absolute_url()`

## 6. 後台

- `PostAdmin`
  - 列表欄位：標題、狀態、發布時間、連結
  - 輸入標題時自動產生 slug（`prepopulated_fields`）
  - 用 inline 編輯題目（`QuestionInline`）
  - 編輯頁有一個唯讀的「分享」區塊：完整網址（附複製按鈕）、QR code 預覽、「QR をダウンロード」連結（`qr.png?download=1`，會加上 `Content-Disposition: attachment`）
- `QuestionAdmin`：用 inline 編輯選項（`ChoiceInline`），並套用正確選項的驗證
- 後台介面跟著 `LANGUAGE_CODE` 顯示為日文

## 7. 視覺設計：日系極簡

### 語言
- 網站內容和介面文字全部用日文，`<html lang="ja">`，`LANGUAGE_CODE = "ja"`
- 時區：`TIME_ZONE = "Asia/Taipei"`（之後可以再改）
- 日期格式：`2026.11.06`

### 字體
- `font-family: "Zen Kaku Gothic New", "Noto Sans JP", sans-serif;`
- 從 Google Fonts 載入，只用 400 和 700 兩種字重，`display=swap`

### 配色
| 名稱 | 淺色 | 深色 | 用途 |
|---|---|---|---|
| 白磁 | `#F6F6F4` | `#1F1F1D` | 背景 |
| 墨 | `#2A2A28` | `#E8E8E4` | 內文 |
| 鼠 | `#85857F` | `#9A9A94` | 日期、次要文字 |
| 霞 | `#E4E4E0` | `#34342F` | 分隔線、選項外框 |
| 朱 | `#B5432F` | `#D0614C` | 只用於測驗完成的朱印 |

- 用 CSS 變數定義；`prefers-color-scheme: dark` 時切換成深色那一欄

### 排版
- 內文 17px、`line-height: 1.95`、`letter-spacing: 0.04em`
- 內文欄寬 `max-width: 36em`，手機上兩側至少留 20px
- 內文左右對齊（`text-align: justify`）；標題靠左對齊，並設定 `font-feature-settings: "palt"`
- 標題只有三級（文章標題、h2、h3），用字級與留白區分，不加裝飾
- 按鈕和選項框的圓角是 6px

### 頁面
- **首頁**：站名，加上文章列表。每一項包含日期、標題、摘要，右側放正方形的封面縮圖（沒有封面就不顯示）。項目之間只用一條霞色細線分隔，不使用卡片；底部是「前へ／次へ」分頁
- **文章頁**：返回站名的連結、16:9 滿版封面、標題、日期、內文，最後是測驗區
- **404**：日文說明找不到頁面，並附上回首頁的連結

### 動態
- 全站唯一的非互動動態是朱印蓋下的動畫（縮放加淡入，約 300ms）
- 開啟 `prefers-reduced-motion` 時，朱印直接出現，不播動畫
- 沒有 hover 動畫，也沒有進場效果

### OG 與 meta
- 每頁輸出 `og:title`、`og:description`（摘要）、`og:image`（封面的絕對網址；沒有封面時用預設圖）、`og:url`、`twitter:card=summary_large_image`

### 改版（2026-11-06）：米色、側邊欄、卡片
使用者要求以下變更，並取代本節前面的配色與首頁版面：
- 配色改為米色系：生成り `#F8F3EA`（背景）、白茶 `#FFFCF6`（卡片／側邊欄）、焦茶 `#3B3229`（內文）、枯茶 `#8C7F70`（次要文字）、砂 `#E8DFD0`（外框）；朱 `#B5432F` 仍然只用於朱印
- 左側固定 220px 的側邊欄：站名、「ホーム」（`/`，目前只有大標題「EIEI」）、「ブログ」（`/blog/`，文章卡片列表；文章頁也算在這一項）、IG／X 圖示
- 首頁改為卡片格狀（`auto-fill, minmax(260px, 1fr)`）：16:9 封面（沒有封面時顯示砂色塊）、日期、標題、兩行摘要
- 手機版暫不優化；寬度 760px 以下時，側邊欄疊在頁面上方
- 不提供深色模式：網站固定為米色（`<meta name="color-scheme" content="light">`），取代 §7 的深色配色
- CSS 網址帶 `?v=<檔案修改時間>`，改 CSS 後瀏覽器會重新下載

## 8. 測驗

### 資料傳遞
- `post_detail` 把題目整理成 list of dict（`text`、`explanation`、`choices[{text, correct}]`），用 `json_script` 嵌入頁面
- 文章沒有任何題目時，整個測驗區不渲染

### 互動流程（`static/posts/quiz.js`）
1. 「理解度チェック」按鈕預設有 `hidden` 屬性，由 JS 移除後才顯示
2. 按下後展開測驗區，一次顯示一題，上方標示「第1問 / 全3問」
3. 讀者點選項後，所有選項鎖定；正確或錯誤用顏色加 ✓／✗ 圖示標示，並展開解說，接著顯示「次の問題」按鈕
4. 最後一題答完後，顯示「3問中2問正解」，蓋上「読了」朱印，並提供「もう一度」按鈕
5. 不儲存任何狀態

### 改版（2026-11-07）：彈出視窗
- 按「はじめる」後，測驗在畫面中央的 `<dialog>` 彈窗中進行；只有 ✕ 按鈕能關閉（Esc 和點遮罩都不會關閉）
- 答對：選項外框變綠（`#4F8A5B`），右側的綠色圓形勾勾會彈出
- 答錯：只有選到的那個選項變紅（`#C2463D`）、打 ✕ 並輕晃，**不顯示正確答案**；讀者可以繼續選，直到選對為止
- 計分只算第一次就答對的題目

### 無障礙
- 選項使用 `<button>`
- 換題時焦點移到題目標題
- 結果區設 `aria-live="polite"`
- 對錯不只用顏色表示，還有圖示和文字

## 9. 錯誤處理與安全

- Markdown 輸出經過 `nh3` 白名單消毒，允許段落、標題、清單、強調、連結、引用、程式碼、圖片
- `SECRET_KEY`、`DEBUG`、`ALLOWED_HOSTS`、`SITE_URL` 從環境變數讀取，`.env.example` 提供範本，`.env` 不進 git
- 題目資料不完整的情況由 admin 的驗證阻擋（見 §4）
- 404 使用自訂模板

## 10. Docker（只用於本機開發）

- `Dockerfile`：基底是 `python:3.13-slim`，用非 root 使用者執行；先安裝 `requirements.txt` 再複製程式碼；用 `ENTRYPOINT` 執行 `migrate`，`CMD` 是 `runserver 0.0.0.0:8000`
- `compose.yaml`：一個 `web` service
  - 對外開放 `8000:8000`
  - 把專案目錄掛載到 `/app`，改程式碼會自動重新載入
  - 掛載 volume `data` 到 `/data`：資料庫在 `/data/db.sqlite3`，上傳檔在 `/data/media/`
  - 用 `env_file: .env` 讀取設定
- `.dockerignore`：排除 `.git`、`__pycache__`、`.env`、`*.sqlite3`、`media/`
- 常用指令：
  ```bash
  docker compose up
  docker compose exec web python manage.py createsuperuser
  docker compose exec web python manage.py test
  ```
- 前置條件：在 Docker Desktop 開啟 WSL 2 整合（目前這台 WSL 裡還沒有 `docker` 指令）

## 10b. 公開：Cloudflare Pages（2026-11-07 追加）
- 公開網站為靜態檔案：`manage.py export_site --site-url <URL>` 用 Django test client 輸出所有公開頁面、QR PNG、`search-index.json`、`404.html`、`posts/` 的靜態檔和已發布文章的封面到 `dist/`；草稿不輸出
- 為了能靜態化：分頁改為 `/page/N/`、對象＋分類改為 `/for/<a>/c/<cat>/`、搜尋改為 `/search/` 在瀏覽器過濾 `search-index.json`
- `dist/` 進 git；Cloudflare Pages 連 GitHub，Build command 留空、Output directory `dist`
- 公開網站沒有後台；寫文章仍在本機 Docker 的後台，之後執行 `scripts/publish.sh`

## 11. 測試（Django `TestCase`）

- **Models**：`published()` 的篩選、自動填入 `published_at`、`body_html` 會移除 `<script>`
- **Views**：
  - 首頁只列出已發布的文章，並且有分頁
  - 草稿對匿名讀者回 404，staff 可以預覽
  - 文章頁有輸出 OG 標籤
  - 沒有題目時不渲染測驗區；有題目時 `json_script` 的內容正確
- **QR**：`posts/qr.py` 的 `share_url(post)` 回傳 `SITE_URL` 加文章路徑（直接用單元測試驗證，不解碼圖片，避免依賴系統的 zbar 函式庫）；`qr.png` 回應是 `image/png`，而且是有效的 PNG（用 Pillow 開得起來）；`?download=1` 時有 `Content-Disposition: attachment`；草稿回 404
- **Admin**：正確選項 0 個或 2 個時驗證失敗，剛好 1 個時通過
- **前端**：在瀏覽器手動操作並截圖驗證，包括手機寬度、測驗流程、深色模式

## 12. 範例內容

- 用 management command `python manage.py seed_sample` 建立一篇已發布的日文範例文章，附 3 題範例題目，用來確認版面與測驗流程。這個指令可以重複執行：slug 已經存在時就跳過，不會重複建立
