# CLAUDE.md — سرخیابون (Sarkhiaboon)

Virtual clothing try-on (پرو مجازی لباس) shopping app for client **Mr. Ebrahimi**.
Developer: Davoad Eivazkhani (freelance, Tehran). Talk to Davoad in **Persian** unless he writes in English.

Read these before doing any work:
1. `docs/PROJECT_CONTEXT.md` — business context: agreements, scope, price, client decisions, open questions (Persian).
2. `docs/DEVELOPMENT_LOG.md` — full technical build log of the backend (Persian). **Every part you build gets a section added here**, with complete explanation (files, decisions and why, endpoints, tests, known limits). This is a standing requirement from Davoad.

## Status
- **Backend: done and verified** (Django API — accounts, catalog, try-on, orders/payment). 167 tests pass (also on PostgreSQL 16), live e2e journey 27 checks (also behind nginx/HTTPS with real Celery), OpenAPI schema clean (`--fail-on-warn`).
- **Mobile app: built** (`mobile/`, Expo SDK 58 + TypeScript + Expo Router). All screens done; full customer journey verified on the web build against the live backend (DEVELOPMENT_LOG §7). Push notifications (`apps/notifications`, `lib/push.ts`) and offline catalog cache (`lib/offline.ts`) built (DEVELOPMENT_LOG §11–12). Not yet run on a physical device; push needs `extra.eas.projectId` in app.json.
- **Store layout (Nov 2026, client request):** red entry screens; home = 3 top slides + category photo tiles + ad slides; category pages with subcategories (مانتو → مدرسه/اداری/مجلسی/راحتی) and their own sliders; products belong to registered shops (`Shop`) and open the shop page; ad slides while try-on runs; try-on results stay in-app only (no share/download, memory-only image cache). DEVELOPMENT_LOG §8.
- **Store operations (§15):** `StoreSettings` in the admin (shipping, support, policies; `GET /store/`), staff order steps via `orders.services.change_status`, refund tracking, account deletion (`account_deleted` signal), payment return per client (`PAYMENT_RESULT_URL` / `_WEB`). Web app has a laptop layout from 900 px (`WebShell`, `useGrid`, `narrowScreen`).
- **Try-on engine:** FASHN API provider built (`providers/fashn.py`, §13): v1.6 for clothes, tryon-max for shoes; waiting for the client's API key.
- **Live test deployment (27 Dec 2026):** Ubuntu 24.04 VPS, project in `/opt/sarkhiaboon`. API https://api.botiksarekhiabon.ir, web build of the app https://app.botiksarekhiabon.ir (files in `deploy/web/`, not in git). SMS/payment/try-on still Console/Sandbox/Mock. The old cPanel host only manages DNS. DEVELOPMENT_LOG §14.
- **Try-on model licence:** CatVTON is CC BY-NC-SA (non-commercial). Do not deploy it for this app without written permission; candidates in PROJECT_CONTEXT.
- **Production deploy:** `deploy/` (compose prod, nginx, certbot, backups) + Persian guide `docs/DEPLOY.md` (§10). Use `select_for_update(of=("self",))` whenever the query has `select_related` on a nullable FK (PostgreSQL rejects it; SQLite hides it).
- **Client (Nov 2026):** already has Enamad, SMS panel, a **direct bank gateway** (not Zarinpal), domain and server. Pending: bank name and SMS provider → new classes in `orders/gateways.py` / `accounts/sms.py`.
- **Next:** (a) run the app on real Android/iOS devices, (b) real FASHN test with the client key + vendor panel once the contract addendum is signed, (c) client-doc updates once price, payment terms and scope are confirmed.
- Not yet done: RunPod / Kavenegar / Zarinpal only tested against mocked HTTP; FASHN only tested against mocked HTTP (needs the client key); blur threshold needs calibration on real photos.

## Layout
```
backend/            Django project (manage.py here)
  config/           settings (all config from env vars), urls, celery
  apps/core         base model, pagination, exception handler, OptionalJWTAuthentication, testing helpers
  apps/accounts     phone + OTP login, guest users, guest→user merge (signal `guest_merged`)
  apps/catalog      categories, shops, products, variants, banners, favorites, seed_demo; catalog_template + import_catalog (client Excel)
  apps/tryon        person photos, try-on jobs, swappable providers (mock / RunPod / FASHN), quotas, cache
  apps/orders       cart, addresses, checkout (stock reservation), payment gateways (sandbox / Zarinpal)
  apps/notifications push devices + swappable PUSH_BACKEND (log / Expo); pushes on try-on finished and order status
  scripts/smoke_test.py   live HTTP end-to-end journey
mobile/             Expo app (src/app = screens, src/components, src/lib, src/theme); scripts/web_journey.py = e2e check
deploy/             production compose, nginx template, init-ssl.sh, prod.sh, backup.sh
docs/               DEVELOPMENT_LOG.md, PROJECT_CONTEXT.md, DEPLOY.md, client/ (proposals, roadmap, contract — PDF+DOCX)
tools/docs/         scripts used to generate the Persian RTL client documents
```

## Commands (run from `backend/`)
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export DJANGO_DEBUG=true CELERY_TASK_ALWAYS_EAGER=true # Windows PowerShell: $env:DJANGO_DEBUG="true"; $env:CELERY_TASK_ALWAYS_EAGER="true"
python manage.py migrate && python manage.py seed_demo
python manage.py runserver                              # API docs: /api/docs/  admin: /admin/
python manage.py test                                   # must stay green
python manage.py spectacular --file schema.yml --validate --fail-on-warn
python scripts/smoke_test.py --base http://127.0.0.1:8000 --log server.log
```
Full stack (dev): `cp .env.example .env && docker compose up --build`. Production: `./deploy/init-ssl.sh` once, then `./deploy/prod.sh up -d --build` (docs/DEPLOY.md).

## Conventions (keep them)
- Python 3.11, Django 5.1, DRF, simplejwt, Celery+Redis. PostgreSQL if `POSTGRES_DB` set, else SQLite.
- API under `/api/v1/`. Code identifiers/comments in English; every user-facing message in Persian.
- No secrets in code — everything via env vars; add new ones to `.env.example`.
- External services are **swappable by dotted path in settings**: `TRYON["PROVIDER"]`, `SMS_BACKEND`, `PAYMENT_GATEWAY`, `PUSH_BACKEND`. Add new engines as new classes, don't branch inside existing ones.
- Prices are integer **Toman**; Zarinpal receives Rial (×10).
- Tests use `apps.core.testing.APITestBase` (clears cache, patches throttle rates, temp MEDIA_ROOT), `EagerCeleryMixin`, `tryon_settings(...)`, catalog factories in `apps/catalog/testing.py`. Add tests with every feature; run the full suite and the schema check before calling anything done.
- Privacy: person photos stripped of EXIF/GPS, random filenames, auto-deleted (`PERSON_PHOTO_RETENTION_HOURS`), never previewed in admin.

## GPU worker contract (what the RunPod handler must return)
Input sent by `apps/tryon/providers/runpod.py`: `{"input": {"person_image": <base64 JPEG>, "garment_image": <base64>, "category": "upper_body|lower_body|dresses", "job_id": "<uuid>"}}`.
Output: `{"image": "<base64>", "format": "png"}` on success, or `{"error": "<message>"}`. See DEVELOPMENT_LOG §4 (بخش ۴ — اتصال به RunPod) for exact fields, timeouts and retry behaviour. Server already records RunPod `delayTime`/`executionTime`.

## Mobile app (`mobile/`)
- Expo SDK 58 changes often — check installed type definitions in `node_modules` before using an Expo API (see `mobile/AGENTS.md`). E.g. js-tabs `tabBar` gets `emitter`/`navigateToTab`, not `navigation`.
- Install packages with `EXPO_OFFLINE=1 npx expo install <pkg>` if the Expo API is unreachable. Typecheck: `npx tsc --noEmit`.
- Design system in `src/theme/tokens.ts` (red `anar` is for the entry screens only). The arch (`components/Arch.tsx`) frames ONLY try-on-able things — keep that rule. Fonts: Lalezar (display), Vazirmatn (text). Use start/end, never left/right; wrap digit runs in `ltr()` from `lib/format.ts`.
- Deep link scheme `sarkhiaboon://` — payment result returns to `sarkhiaboon://payment/result` (web dev: set server `PAYMENT_RESULT_URL=http://localhost:8081/payment/result`).
- Guest session is created automatically on first launch; OTP verify is sent with the guest token so the server merges cart/closet/favorites.

## Client documents (Persian)
- Must be fully **right-aligned RTL**, font **Vazirmatn**; headings/bullets use alignment START, body JUSTIFIED; sectPr gets `<w:bidi/>` (see `tools/docs/patch_rtl.py`). No explicit page breaks.
- Only **one** version of each document (no alternate versions).
- When Davoad asks for messages to the client without prices: say only that costs increase as items are added.
