# 日文知識分享部落格 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal：** 做一個用 Django 和 SQLite 的日文部落格。文章用 Markdown 撰寫、可以上傳封面、附單選理解度測驗，後台能產生分享連結與 QR code，並用 Docker 在本機執行。

**Architecture：** 一個 Django 專案 `config`，只有一個 app `posts`。頁面全部用 Django template 在伺服器端渲染；測驗是一支原生 JS，從 `json_script` 讀取題目。Markdown 轉換和 QR 產生各自放在獨立的模組（`posts/markdown.py`、`posts/qr.py`）。

**Tech Stack：** Python 3.13、Django 5.2 LTS、markdown、nh3、qrcode[pil]、Pillow、Docker Compose

**Spec：** `docs/superpowers/specs/2026-11-06-japanese-blog-design.md`

## Global Constraints

- 網站內容和介面文字一律用日文；`<html lang="ja">`、`LANGUAGE_CODE = "ja"`、`TIME_ZONE = "Asia/Taipei"`、`USE_TZ = True`
- 日期顯示格式 `2026.11.06`（template filter `date:"Y.m.d"`）
- 字體：`"Zen Kaku Gothic New", "Noto Sans JP", sans-serif`，從 Google Fonts 載入，只用 400 和 700 字重，`display=swap`
- 配色只用 spec §7 的五個 token（白磁、墨、鼠、霞、朱，各有淺色和深色值），朱只用在朱印
- 設定值從環境變數讀取：`SECRET_KEY`、`DEBUG`、`ALLOWED_HOSTS`（逗號分隔）、`SITE_URL`（不含結尾的 `/`）、`DATA_DIR`（預設是專案根目錄；Docker 裡是 `/data`）
- 資料庫路徑是 `DATA_DIR/db.sqlite3`，上傳檔放在 `DATA_DIR/media/`，`MEDIA_URL = "/media/"`
- 不做讀者登入、不儲存測驗結果、不加正式部署元件（gunicorn、WhiteNoise）
- 測試指令：本機是 `.venv/bin/python manage.py test`，Docker 裡是 `docker compose exec web python manage.py test`。兩者等價；Docker 還沒能用之前，先用本機 venv

## Review Focus

1. **日文 slug**：Django 的 `<slug:>` 路徑轉換器只接受 ASCII，所以日文 slug 會直接 404。網址一律用 `<str:slug>`，並在 Task 3 測試 `/p/生活の工夫/` 會回 200
2. **QR 裡的網址編碼**：日文 slug 的分享網址必須經過百分比編碼，手機掃碼後才開得了。Task 2 要測 `share_url()` 回傳的是編碼後的網址
3. **分頁參數異常**：`?page=abc` 或 `?page=999` 不能噴 500。用 `Paginator.get_page()` 處理，Task 3 要測
4. **`javascript:` 連結**：Markdown 裡寫 `[x](javascript:alert(1))` 時，輸出不能有可執行的 href。Task 1 要測
5. **題目文字含 `</script>`**：`json_script` 必須正確跳脫，不能讓頁面提早結束 script 區塊。Task 3 要測

---

## File Structure

| 檔案 | 職責 |
|---|---|
| `requirements.txt` | 套件版本 |
| `config/settings.py` | 從環境變數讀取的設定 |
| `config/urls.py` | 掛上 `posts.urls`、`admin`；`DEBUG` 時提供 media |
| `posts/models.py` | `Post`、`PostQuerySet`、`Question`、`Choice` |
| `posts/markdown.py` | `render_markdown(text) -> str` |
| `posts/qr.py` | `share_url(post) -> str`、`qr_png(url) -> bytes` |
| `posts/views.py` | `post_list`、`post_detail`、`post_qr` |
| `posts/quiz.py` | `quiz_payload(post) -> list[dict]` |
| `posts/urls.py` | 路由 |
| `posts/context_processors.py` | 把 `SITE_NAME` 提供給 template |
| `posts/admin.py` | 後台、選項驗證、分享區塊 |
| `posts/management/commands/seed_sample.py` | 建立範例文章 |
| `templates/base.html`、`templates/404.html` | 共用版型、404 頁 |
| `posts/templates/posts/post_list.html`、`post_detail.html`、`_quiz.html` | 頁面 |
| `posts/static/posts/style.css`、`quiz.js`、`og-default.png` | 前端 |
| `posts/tests/test_*.py` | 測試 |
| `Dockerfile`、`compose.yaml`、`.dockerignore`、`.env.example`、`entrypoint.sh` | Docker |

---

### Task 0：專案骨架與 Docker

**Files：**
- Create：`requirements.txt`、`manage.py`、`config/`（`django-admin startproject config .`）、`posts/`（`startapp posts`）、`Dockerfile`、`compose.yaml`、`.dockerignore`、`.env.example`、`entrypoint.sh`、`posts/tests/__init__.py`、`posts/tests/test_settings.py`
- Modify：`config/settings.py`

**Interfaces：**
- Produces：`settings.SITE_URL: str`、`settings.DATA_DIR: Path`；`posts` 已加進 `INSTALLED_APPS`；`TEMPLATES[0]["DIRS"] = [BASE_DIR / "templates"]`

- [ ] **Step 1：建立 venv 並安裝套件**

`requirements.txt`：
```
Django~=5.2.0
markdown~=3.7
nh3~=0.2
qrcode[pil]~=8.0
Pillow~=11.0
```
Run：`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
Expected：成功安裝。接著跑 `.venv/bin/django-admin startproject config .` 和 `.venv/bin/python manage.py startapp posts`，把 `posts/tests.py` 刪掉，改成 `posts/tests/` 套件

- [ ] **Step 2：寫失敗的測試** `posts/tests/test_settings.py`

```python
class SettingsTests(SimpleTestCase):
    def test_locale(self):
        assert settings.LANGUAGE_CODE == "ja"
        assert settings.TIME_ZONE == "Asia/Taipei"

    def test_site_url_has_no_trailing_slash(self):
        assert not settings.SITE_URL.endswith("/")

    def test_db_and_media_live_in_data_dir(self):
        assert Path(settings.DATABASES["default"]["NAME"]).parent == settings.DATA_DIR
        assert Path(settings.MEDIA_ROOT) == settings.DATA_DIR / "media"
```

- [ ] **Step 3：執行並確認失敗**

Run：`.venv/bin/python manage.py test posts.tests.test_settings`
Expected：FAIL，因為 `LANGUAGE_CODE` 還是 `en-us`，而且沒有 `SITE_URL`

- [ ] **Step 4：改 `config/settings.py`**

- 用 `os.environ` 讀取 Global Constraints 列出的變數。開發用預設值：`SECRET_KEY="dev-insecure"`、`DEBUG="1"`、`ALLOWED_HOSTS="localhost,127.0.0.1"`、`SITE_URL="http://localhost:8000"`、`DATA_DIR=BASE_DIR`
- `SITE_URL` 讀進來後做 `.rstrip("/")`
- `INSTALLED_APPS` 加入 `"posts"`
- 設定 `STATIC_URL = "static/"`

- [ ] **Step 5：執行並確認通過**

Run：`.venv/bin/python manage.py test posts.tests.test_settings`
Expected：3 tests OK

- [ ] **Step 6：Docker 檔案**

- `Dockerfile`：
  - `FROM python:3.13-slim`，設定 `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data`
  - `WORKDIR /app`
  - 先 `COPY requirements.txt` 再 `pip install --no-cache-dir`，然後 `COPY . .`
  - 建立 uid 1000 的使用者 `app`，並把 `/data` 的擁有者設成 `app`；`USER app`
  - `ENTRYPOINT ["./entrypoint.sh"]`，`CMD ["python","manage.py","runserver","0.0.0.0:8000"]`
- `entrypoint.sh`：`set -e; python manage.py migrate --noinput; exec "$@"`（要 `chmod +x`）
- `compose.yaml`：`web` service 用 `build: .`；`ports: ["8000:8000"]`；`env_file: .env`；`volumes: [".:/app", "data:/data"]`；最上層宣告 `volumes: {data: {}}`
- `.env.example`：列出 Global Constraints 的五個變數和開發用的值，並寫 `DATA_DIR=/data`
- `.dockerignore`：`.git`、`.venv`、`__pycache__`、`.env`、`*.sqlite3`、`media/`

- [ ] **Step 7：驗證 Docker（Docker 能用時才做；不能用就在回報中註明並跳過）**

Run：`cp .env.example .env && docker compose up -d --build && curl -sI localhost:8000/admin/login/ | head -1`
Expected：`HTTP/1.1 200 OK`

- [ ] **Step 8：Commit**

```bash
git add -A && git commit -m "chore: scaffold Django project with Docker dev setup"
```

---

### Task 1：Models 與 Markdown

**Files：**
- Create：`posts/markdown.py`、`posts/tests/factories.py`（`make_post(**kw) -> Post`，預設 `title="t"`、`summary="s"`、`body="b"`）、`posts/tests/test_markdown.py`、`posts/tests/test_models.py`
- Modify：`posts/models.py`

**Interfaces：**
- Produces：
  - `render_markdown(text: str) -> str`
  - `Post`，欄位照 spec §4；`Post.Status.DRAFT == "draft"`、`Post.Status.PUBLISHED == "published"`（`TextChoices`，label 是「下書き」和「公開」）
  - `Post.objects.published() -> QuerySet`，依 `-published_at` 排序
  - `Post.body_html: str`（`cached_property`）、`Post.get_absolute_url() -> str`（`reverse("posts:detail", args=[slug])`，路由在 Task 3 建立）
  - `Question(post, text, explanation, order)`，`Meta.ordering = ["order", "id"]`
  - `Choice(question, text, is_correct)`，`Meta.ordering = ["id"]`

- [ ] **Step 1：寫失敗的測試** `test_markdown.py`

```python
def test_renders_basic_markdown():
    html = render_markdown("## 見出し\n\n- a\n- **b**")
    assert "<h2>見出し</h2>" in html and "<li><strong>b</strong></li>" in html

def test_strips_script():
    assert "<script" not in render_markdown("x<script>alert(1)</script>")

def test_strips_javascript_href():            # Review Focus 4
    assert "javascript:" not in render_markdown("[x](javascript:alert(1))")

def test_keeps_safe_link_and_image():
    html = render_markdown("[a](https://e.com) ![b](/media/c.png)")
    assert 'href="https://e.com"' in html and 'src="/media/c.png"' in html
```

- [ ] **Step 2：執行並確認失敗**

Run：`.venv/bin/python manage.py test posts.tests.test_markdown`
Expected：ImportError

- [ ] **Step 3：實作 `render_markdown`**

先用 `markdown.markdown(text, extensions=["extra", "sane_lists"])` 轉換，再用 `nh3.clean()` 消毒。白名單 tags：`p h2 h3 h4 ul ol li strong em a blockquote code pre img hr br table thead tbody tr th td`；attributes：`a: href title`、`img: src alt title`；`url_schemes={"http","https","mailto"}`

- [ ] **Step 4：執行並確認通過**

Run：同 Step 2。Expected：4 OK

- [ ] **Step 5：寫失敗的測試** `test_models.py`

```python
def test_published_excludes_drafts_and_future(self):
    now = timezone.now()
    a = make_post(slug="a", status="published", published_at=now - timedelta(days=1))
    make_post(slug="b", status="draft")
    make_post(slug="c", status="published", published_at=now + timedelta(days=1))
    assert list(Post.objects.published()) == [a]

def test_published_orders_newest_first(self): ...   # 建兩篇，斷言順序是新的在前

def test_publishing_fills_published_at(self):
    p = make_post(slug="d", status="published", published_at=None)
    assert p.published_at is not None

def test_draft_keeps_published_at_empty(self):
    assert make_post(slug="e", status="draft").published_at is None

def test_body_html_is_sanitized(self):
    assert "<script" not in make_post(slug="f", body="<script>x</script>").body_html

def test_unicode_slug_allowed(self):
    make_post(slug="生活の工夫").full_clean()   # 不應拋出例外
```
`make_post` 從 `posts/tests/factories.py` import。

- [ ] **Step 6：執行並確認失敗**

Run：`.venv/bin/python manage.py test posts.tests.test_models`
Expected：ImportError，`Post` 還不存在

- [ ] **Step 7：實作 `posts/models.py`**

- 照 Interfaces 定義 model
- `Post.save()` 裡：如果 `status == PUBLISHED` 且 `published_at is None`，就設成 `timezone.now()`
- `cover` 是 `ImageField(upload_to="covers/", blank=True)`
- `slug` 是 `SlugField(unique=True, allow_unicode=True)`
- 欄位的 `verbose_name` 用日文（タイトル、スラッグ、概要、本文、カバー画像、状態、公開日時）
- 執行 `makemigrations posts`

- [ ] **Step 8：執行並確認通過**

Run：`.venv/bin/python manage.py test posts`
Expected：全部 OK。`get_absolute_url` 這時還沒被測試呼叫，所以不受路由缺少的影響

- [ ] **Step 9：Commit**

```bash
git add -A && git commit -m "feat: add Post/Question/Choice models and sanitized markdown"
```

---

### Task 2：分享網址與 QR code

**Files：**
- Create：`posts/qr.py`、`posts/tests/test_qr.py`

**Interfaces：**
- Consumes：`Post.get_absolute_url()`
- Produces：`share_url(post: Post) -> str`、`qr_png(url: str) -> bytes`

> 這個 task 需要 `posts:detail` 路由存在。先建立 `posts/urls.py`，內容只有 `app_name = "posts"` 和 `path("p/<str:slug>/", views.post_detail, name="detail")`，view 先暫時 `raise Http404`；再在 `config/urls.py` 加上 `path("", include("posts.urls"))`。Task 3 會換成真正的實作。

- [ ] **Step 1：寫失敗的測試**

```python
@override_settings(SITE_URL="https://example.com")
def test_share_url_is_absolute(self):
    assert share_url(make_post(slug="abc")) == "https://example.com/p/abc/"

@override_settings(SITE_URL="https://example.com")
def test_share_url_percent_encodes_japanese(self):        # Review Focus 2
    assert share_url(make_post(slug="生活")) == "https://example.com/p/%E7%94%9F%E6%B4%BB/"

def test_qr_png_is_valid_png(self):
    img = Image.open(io.BytesIO(qr_png("https://example.com/")))
    assert img.format == "PNG"
```
（`make_post` 來自 Task 1 的 `posts/tests/factories.py`）

- [ ] **Step 2：執行並確認失敗**

Run：`.venv/bin/python manage.py test posts.tests.test_qr`
Expected：ImportError

- [ ] **Step 3：實作**

- `share_url`：`settings.SITE_URL + post.get_absolute_url()`。`reverse()` 本身就會做 IRI 轉 URI 的編碼
- `qr_png`：用 `qrcode.make(url, box_size=10, border=4)` 產生圖片，存進 `BytesIO`，格式是 PNG

- [ ] **Step 4：執行並確認通過**；**Step 5：Commit** `feat: add share URL and QR PNG helpers`

---

### Task 3：Views、templates、OG、測驗資料

**Files：**
- Create：`posts/quiz.py`、`posts/context_processors.py`、`posts/views.py`、`templates/base.html`、`templates/404.html`、`posts/templates/posts/post_list.html`、`post_detail.html`、`_quiz.html`、`posts/static/posts/og-default.png`（1200×630，白磁底色加墨色站名，用 Pillow 產生一次就好）、`posts/tests/test_views.py`
- Modify：`posts/urls.py`、`config/urls.py`

**Interfaces：**
- Consumes：`Post.objects.published()`、`share_url`、`qr_png`
- Produces：
  - URL names：`posts:list`（`/`）、`posts:detail`（`/p/<str:slug>/`）、`posts:qr`（`/p/<str:slug>/qr.png`）
  - `quiz_payload(post) -> list[{"text": str, "explanation": str, "choices": [{"text": str, "correct": bool}]}]`
  - template 中的 `<script id="quiz-data" type="application/json">`，以及容器 `<section class="quiz" data-quiz>`（Task 5 的 JS 會用）
  - 站名常數 `SITE_NAME = "暮らしの処方箋"`，放在 `config/settings.py`，並由 context processor `posts.context_processors.site` 提供給 template

- [ ] **Step 1：寫失敗的測試** `test_views.py`

```python
def test_list_shows_only_published(self):      # 草稿不出現
def test_list_paginates_by_10(self):           # 11 篇已發布，第 1 頁有 10 篇，?page=2 有 1 篇
def test_list_bad_page_param(self):            # Review Focus 3
    for q in ("abc", "999"):
        assert self.client.get(f"/?page={q}").status_code == 200
def test_detail_published_200(self):
def test_detail_unicode_slug_200(self):        # Review Focus 1：/p/生活の工夫/
def test_detail_draft_404_for_anonymous(self):
def test_detail_draft_visible_to_staff(self):  # 回 200，而且有「下書きプレビュー」
def test_detail_missing_404_uses_template(self):  # 回應含「ページが見つかりません」
def test_detail_og_tags(self):                 # og:title、og:description、og:url（等於 share_url）、og:image 是絕對網址
def test_detail_without_questions_has_no_quiz(self):   # 回應不含 'data-quiz'
def test_detail_quiz_json(self):               # 1 題 2 選項，解析 #quiz-data 內容後等於 quiz_payload(post)
def test_quiz_json_escapes_script_tag(self):   # Review Focus 5：題目是 "</script><b>x"，原始 HTML 不含 "</script><b>"
def test_qr_returns_png(self):                 # Content-Type 是 image/png
def test_qr_download_header(self):             # ?download=1 時，Content-Disposition 以 attachment 開頭
def test_qr_draft_404(self):
```
404 的測試要在 `@override_settings(DEBUG=False)` 下執行。

- [ ] **Step 2：執行並確認失敗**

Run：`.venv/bin/python manage.py test posts.tests.test_views`
Expected：FAIL 或 ImportError

- [ ] **Step 3：實作 `quiz_payload`、views 與 urls**

- 草稿可見性：`post_detail` 和 `post_qr` 共用 `_get_visible_post(request, slug)`。staff 可以看到所有文章，其他人只能看到 `published()`
- 列表用 `Paginator(qs, 10).get_page(request.GET.get("page"))`
- `post_qr`：回傳 `HttpResponse(qr_png(share_url(post)), content_type="image/png")`；有 `download` 參數時加上 `Content-Disposition: attachment; filename="<slug>-qr.png"`。檔名含日文時，用 `django.utils.http.content_disposition_header`
- `config/urls.py`：在 `DEBUG` 時加上 `static(MEDIA_URL, document_root=MEDIA_ROOT)`
- `quiz_payload` 要用 `prefetch_related("choices")`

- [ ] **Step 4：實作 templates**

- `base.html`：`lang="ja"`、viewport、Google Fonts 的 `<link>`、`style.css`、`{% block meta %}`、頁首的站名連到 `/`
- OG 區塊：
  - `og:url` 用 `share_url`
  - `og:image`：有封面時是 `SITE_URL + post.cover.url`，沒有就用 `SITE_URL + static("posts/og-default.png")`
  - 加上 `twitter:card=summary_large_image`
- 首頁和文章頁的結構照 spec §7。介面文字：
  - 分頁「前へ」「次へ」
  - 首頁沒有文章時顯示「まだ記事がありません。」
- `_quiz.html`：只在有題目時被 include。內容包括：
  - `{{ quiz|json_script:"quiz-data" }}`
  - 一個帶 `hidden` 屬性的按鈕「理解度チェック」
  - 一個空的作答區
  - 一個 `aria-live="polite"` 的結果區
- `404.html`：「ページが見つかりません」，以及「トップへ戻る」連結

- [ ] **Step 5：執行並確認通過**

Run：`.venv/bin/python manage.py test posts`
Expected：全部 OK

- [ ] **Step 6：Commit** `feat: add list/detail/QR views with OG meta and quiz payload`

---

### Task 4：後台

**Files：**
- Modify：`posts/admin.py`
- Create：`posts/templates/admin/posts/post/change_form.html`（只擴充 `after_field_sets` 區塊）、`posts/tests/test_admin.py`

**Interfaces：**
- Consumes：`share_url`、URL name `posts:qr`
- Produces：`ChoiceInlineFormSet(BaseInlineFormSet)`，`clean()` 會在不符合條件時拋出 `ValidationError`

- [ ] **Step 1：寫失敗的測試**

```python
def test_zero_correct_rejected(self):    # 2 個選項都是 False，formset.is_valid() 應為 False
def test_two_correct_rejected(self):
def test_one_correct_accepted(self):
def test_single_choice_rejected(self):   # 只有 1 個選項
def test_deleted_choices_ignored(self):  # 有一個被標記 DELETE 的正確選項，不算在內
def test_change_page_shows_share_block(self):   # superuser 打開文章編輯頁，內容含 share_url 和 'qr.png?download=1'
```
用 `inlineformset_factory(Question, Choice, formset=ChoiceInlineFormSet, fields=["text","is_correct"], extra=0)` 搭配 management form 資料來測。

- [ ] **Step 2：執行並確認失敗**

- [ ] **Step 3：實作**

- `ChoiceInlineFormSet.clean()`：統計沒有被刪除、而且有填內容的表單；數量少於 2，或 `is_correct` 不是剛好 1 個時，拋出錯誤
  - 錯誤訊息：「選択肢は2つ以上必要です。」「正解はちょうど1つ選んでください。」
- `PostAdmin`：
  - `list_display = ("title", "status", "published_at")`，`list_filter = ("status",)`
  - `prepopulated_fields = {"slug": ("title",)}`
  - `inlines = [QuestionInline]`（`StackedInline`，欄位是 `text`、`explanation`、`order`）
  - 在 `change_view` 的 `extra_context` 傳入 `share_url`
- `QuestionAdmin`：`inlines = [ChoiceInline]`（`TabularInline`，搭配 `formset=ChoiceInlineFormSet`）
- 分享區塊模板：
  - 唯讀的網址輸入框，旁邊有「コピー」按鈕，用 inline 的 `navigator.clipboard.writeText`
  - `<img src="{% url 'posts:qr' original.slug %}" width="160">`
  - 「QRをダウンロード」連結
  - 只在 `original` 存在時顯示（也就是新增文章的頁面不顯示）

- [ ] **Step 4：執行並確認通過**；**Step 5：Commit** `feat: admin with choice validation and share panel`

---

### Task 5：視覺、測驗 JS、範例內容

**Files：**
- Create：`posts/static/posts/style.css`、`posts/static/posts/quiz.js`、`posts/management/__init__.py`、`posts/management/commands/__init__.py`、`posts/management/commands/seed_sample.py`、`posts/tests/test_seed.py`

**Interfaces：**
- Consumes：`#quiz-data`、`[data-quiz]`、`quiz_payload` 的結構
- Produces：`manage.py seed_sample`

- [ ] **Step 1：寫失敗的測試** `test_seed.py`

```python
def test_seed_creates_published_post_with_3_questions(self):
    call_command("seed_sample")
    p = Post.objects.published().get(slug="sample")
    assert p.questions.count() == 3
    assert all(q.choices.filter(is_correct=True).count() == 1 for q in p.questions.all())

def test_seed_is_idempotent(self):
    call_command("seed_sample"); call_command("seed_sample")
    assert Post.objects.filter(slug="sample").count() == 1
```

- [ ] **Step 2：執行並確認失敗**；**Step 3：實作 `seed_sample`**

- 文章 slug 是 `sample`，標題「朝起きられない日の小さな対処法」
- 內文是約 600 字的日文 Markdown，包含 h2、清單和粗體
- 3 題單選題，每題 3 個選項，都附解說
- slug 已經存在時，輸出「既に存在します」並跳過

- [ ] **Step 4：執行並確認通過**

- [ ] **Step 5：`style.css`**

照 spec §7 的 token、字級、行高、欄寬、對齊方式和圓角來寫，並包含深色模式的 media query。

- 朱印：`.seal` 是一個 96px 的圓形，2px 朱色邊框，文字是朱色；稍微旋轉 `-8deg`
- 朱印的進場動畫：`@keyframes stamp`，從 `scale(1.6)`、`opacity 0` 變到 `scale(1)`、`opacity 1`，300ms
- `@media (prefers-reduced-motion: reduce)` 時取消動畫
- 正確和錯誤選項用框線的粗細或樣式加上 ✓／✗ 區分；只有朱印用朱色，對錯的顏色用墨與鼠
- 焦點樣式：`:focus-visible` 時 2px 墨色 outline，`outline-offset: 2px`

- [ ] **Step 6：`quiz.js`**

- `DOMContentLoaded` 時讀取 `#quiz-data`；找不到就直接 return
- 移除開始按鈕的 `hidden`，點擊後依 spec §8 的流程逐題 render
- 介面文字：「第{n}問 / 全{total}問」「次の問題」「{total}問中{correct}問正解」「読了」「もう一度」
- 用 `textContent` 塞入題目文字，不要用 `innerHTML`
- 換題時對題目的 `<h3 tabindex="-1">` 呼叫 `focus()`

- [ ] **Step 7：瀏覽器驗證**

依序執行 `.venv/bin/python manage.py seed_sample` 和 `runserver`，然後確認：

1. 390px 寬度下，首頁和 `/p/sample/` 的版面正常
2. 中英混排的字形正常（全部是 Zen Kaku）
3. 測驗能完整走完一輪，朱印會出現，「もう一度」可以重來
4. 深色模式正常
5. 用鍵盤（Tab、Enter）可以完成作答

每一項都截圖確認；發現問題就修 CSS 或 JS，再重新截圖。

- [ ] **Step 8：全部測試**

Run：`.venv/bin/python manage.py test posts`
Expected：全部 OK

- [ ] **Step 9：Commit** `feat: japanese minimal styles, quiz interaction, sample content`

---

### Task 6：Docker 端到端驗證與 README

**Files：**
- Create：`README.md`（日文或中文都可以；內容包括啟動指令、建立 superuser、`seed_sample`、執行測試）

- [ ] **Step 1：在 Docker 中驗證**（需要 Docker 能用）

Run：
```bash
docker compose up -d --build
docker compose exec web python manage.py test
docker compose exec web python manage.py seed_sample
curl -s localhost:8000/p/sample/ | grep -c 'og:title'
docker compose down && docker compose up -d && curl -s localhost:8000/ | grep -c 朝起きられない
```
Expected：測試全部 OK；兩個 grep 都輸出 `1`（後者證明重建容器後，volume 裡的資料還在）

- [ ] **Step 2：寫 README**；**Step 3：Commit** `docs: add README`
