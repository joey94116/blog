# 暮らしの処方箋

A Japanese blog about everyday difficulties and how to deal with them. Each post ends with a comprehension quiz (single choice, answered in the browser only; results are not saved).

- Django 5.2 + SQLite
- Posts are written in Markdown, with an optional cover image
- The admin can copy a post's URL and download its QR code

## Run locally (Docker)

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8000. The database and uploaded images live in the Docker volume `data` (`/data` inside the container), so they survive rebuilding the container.

```bash
# Create an admin account → http://localhost:8000/admin/
docker compose exec web python manage.py createsuperuser

# Create a sample Japanese post (with a 3-question quiz) → /p/sample/
docker compose exec web python manage.py seed_sample

# Run the tests
docker compose exec web python manage.py test
```

## Publish on PythonAnywhere (with the admin; changes go live on save)

See [docs/deploy-pythonanywhere.md](docs/deploy-pythonanywhere.md) for the steps.

## Publish on Cloudflare Pages (static site)

The public site is **static files**: you still write posts in the local admin, then one command exports the whole site to `dist/`, and Cloudflare Pages deploys it automatically after a push. The public site has no admin, and search runs in the browser instead.

### First-time setup
1. Log in to https://dash.cloudflare.com → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**
2. Allow Cloudflare to read GitHub and pick `joey94116/blog`
3. Build settings:
   - Production branch: `master`
   - Framework preset: **None**
   - Build command: **leave empty**
   - Build output directory: `dist`
4. **Save and Deploy**. When it finishes you get a URL such as `https://blog-xxx.pages.dev`
5. Put that URL in `.env` as `PUBLIC_SITE_URL=https://blog-xxx.pages.dev`, then run "Update the site" below once, so share links, QR codes and Instagram previews point to the right address

### Update the site (after writing posts)
```bash
scripts/publish.sh            # reads PUBLIC_SITE_URL from .env
# or: scripts/publish.sh https://blog-xxx.pages.dev
```
It runs `export_site` in Docker, commits `dist/` and pushes; Cloudflare updates within about a minute. Drafts are not exported.

## Demo with GitHub Codespaces

1. On the repo page on GitHub, click **Code → Codespaces → Create codespace on master**
2. Wait for it to build (about 2–3 minutes the first time; it installs packages and creates the database and the sample post), and the site opens in the browser automatically
3. To let others see it: in the **PORTS** tab at the bottom of VS Code, right-click 8000 → **Port Visibility → Public**, then send them the URL
4. To use the admin, run `python manage.py createsuperuser` in the Codespace terminal

Note: a Codespace stops after about 30 minutes idle, and its URL stops working with it; the data lives only in that Codespace. Codespaces have a free monthly quota, so stop or delete it at https://github.com/codespaces when you're done.

## Without Docker

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

## Writing posts

1. Admin → 記事 (Posts) → 追加 (Add). The スラッグ (slug) fills in automatically from the タイトル (title) and may be Japanese. Pick a カテゴリ (category, required) and one or more 対象 (audiences: 本人 / 保護者 / 友だち・同級生 / 先生). Categories and audiences can both be added or edited in the admin
2. Set the status to 公開 (Published) and save, and the post appears on the home page. An empty publish date is filled with the time of saving; a future date keeps the post hidden until then
3. Add 問題 (questions) at the bottom of the post's edit page, then click each question's 変更 (Change) link to edit its choices (at least 2, exactly 1 correct)
4. The 共有 (Share) section at the very bottom of the edit page has the URL and QR code
5. Languages: every text field has three boxes, [ja] / [ko] / [zh-hant]; filling one is enough. An empty language falls back to the first filled version in the order Japanese → Chinese → Korean
6. Auto-translation: after writing in one language, click "Translate". It saves first, then uses Gemini to **replace** the other two languages with a translation of the language selected in the admin language bar, quiz included. Preview each language with the "Preview" link (`/p/<slug>/?lang=ko`), then switch the post to "Published". Requires `GEMINI_API_KEY` in `.env` (with Docker, run `docker compose up -d --force-recreate` after changing it)

## Languages (interface text)

The language menu in the top right saves the choice in a cookie (`django_language`); the URL stays the same. Fixed interface text lives in `locale/<language>/LC_MESSAGES/django.po` and must be compiled to `.mo` after editing (the `.mo` files are in git, so the server doesn't need to compile them):

```bash
python manage.py makemessages -l ko -l zh_Hant --ignore=.venv   # update .po after adding {% translate %}
python manage.py compilemessages --ignore=.venv                  # needs gettext (apt install gettext)
```

## Settings (environment variables)

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key | `dev-insecure` |
| `DEBUG` | `1` / `0` | `1` |
| `ALLOWED_HOSTS` | Comma-separated | `localhost,127.0.0.1` |
| `SITE_URL` | URL used for share links, QR codes and OG tags, without a trailing `/` | `http://localhost:8000` |
| `PUBLIC_SITE_URL` | Used only by `scripts/publish.sh`: the Cloudflare Pages URL | empty |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated, e.g. `https://*.app.github.dev` (needed when using the admin over an HTTPS domain) | empty |
| `DATA_DIR` | Directory for SQLite and uploaded files | project root (`/data` in Docker) |

Design and implementation plans are in `docs/superpowers/`.
