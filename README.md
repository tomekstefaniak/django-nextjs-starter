# Django & Next.js Web App Starter

## Table of contents

- [1. About](#1-about)
- [2. Running locally](#2-running-locally)
  - [Database](#database)
  - [Backend](#backend)
  - [Frontend](#frontend)
  - [Caddy](#caddy)
  - [Environment variables](#environment-variables)
- [3. Project structure](#3-project-structure)
- [4. Accounts and authentication](#4-accounts-and-authentication)
  - [Linking OAuth accounts](#linking-oauth-accounts)
- [5. Billing (Stripe)](#5-billing-stripe)
- [6. Tests](#6-tests)
- [7. License](#7-license)

## 1. About

A starter template for web apps that need accounts, social login, and subscription billing out of the box. It's a monorepo of two deployables that share one domain in production: a Django REST API and a Next.js frontend serving both the marketing pages and the logged-in app.

Built with:

- **Backend** - Python, Django, Django REST Framework, PostgreSQL, Gunicorn.
- **Frontend** - TypeScript, React, Next.js (App Router), Tailwind CSS.
- **Integrations** - Stripe (subscriptions, Checkout, Billing Portal), Google and GitHub OAuth via Authlib.
- **Infrastructure** - Docker, Docker Compose, Caddy as the reverse proxy and TLS terminator.
- **Testing** - pytest with `pytest-django`.

What's already built:

- **Accounts** - registration with emailed confirmation (no user row exists until the link is clicked), login/logout on session cookies, password reset and change, email change confirmed from the new address, account deletion, and "log out everywhere" session revocation.
- **Social login** - Google and GitHub via `authlib`. The same flow handles signing in with a provider and linking one to an existing account, with rules for the cases that collide.
- **Billing** - Stripe subscriptions through Checkout and the hosted Billing Portal, with a webhook receiver built to survive out-of-order and duplicate delivery.

**Sign in** - password or a social provider, both landing on the same account.

![Sign-in page with Google and GitHub buttons](docs/signin.png)

**Pricing** - what a logged-in subscriber sees: their active plan marked and disabled, every other plan offering a switch through the Stripe portal.

![Pricing page with four plans, the current one marked](docs/pricing.png)

**Account** - credentials, linked providers, and deletion in one place. GitHub is offered because only Google is linked; unlinking the last login method is refused.

![Account settings with connected providers](docs/account.png)

## 2. Running locally

Both deployables run standalone in dev - backend on `:8000`, frontend (Next) on `:3000` - talking to each other over plain HTTP. The frontend proxies `/api/*` to the backend (`rewrites` in `next.config.ts`), so the browser only ever talks to one origin.

### Database

The project doesn't stand up a database of its own - it expects a reachable Postgres instance and a `DATABASE_URL` pointing at it. For local work:

```sh
docker run -d --name postgres -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=app -p 5432:5432 postgres:17
```

which corresponds to `DATABASE_URL=postgres://postgres:postgres@localhost:5432/app`.

### Backend

```sh
cd backend
cp .env.example .env  # fill in the values
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Emails are printed to stdout by default (Django's console backend), so confirmation and password-reset links can be copied straight out of the terminal - no mail provider needed to exercise the flows.

Two management commands are meant to run on a schedule: `cleanup_tokens` deletes expired confirmation tokens, and `sync_subscriptions` re-reads every known subscription from Stripe as a backstop against permanently-missed webhooks. Neither is required for correctness.

### Frontend

```sh
cd frontend
npm install
npm run dev
```

Needs no `.env` of its own - the only variable it reads is `BACKEND_URL` (where to proxy `/api/*`), which defaults to `http://localhost:8000`.

Note that `backend/.env`'s `APP_URL` must point at this dev server (`http://localhost:3000`) rather than at Caddy, since that's what the backend uses to build OAuth redirects and emailed confirmation links.

### Caddy

Only needed to test the production-like routing. Built and run through the root `compose.yaml`:

```sh
docker compose up -d --build
```

This builds the frontend image, so frontend changes require a rebuild (`--build`) to show up.

### Environment variables

Two env files, one per environment. The same values differ between them, which is the thing to watch:

- **`backend/.env`** - for local dev server. `DATABASE_URL` points at `localhost`, `APP_URL` at the Next dev server (`http://localhost:3000`).
- **root `.env`** - for containers, via `compose.yaml`. `DATABASE_URL` points at `host.docker.internal`, `APP_URL` at Caddy. `backend/.env` is excluded from the Docker build context, so it has no effect here.

The frontend has no `.env` of its own. See `.env.example` in the root and in `backend/` for the full list.

## 3. Project structure

### backend/

Django REST Framework API, session-cookie auth, Postgres. Four apps mounted under `/api/`:

- **api/** - just `CsrfView`, primes the `csrftoken` cookie.
- **users/** - registration, login/logout, password reset/change, email change, account deletion. All email-confirmation flows follow the same shape: a UUID-keyed single-use token, a mail with a link containing the token id, a confirm endpoint. Registration/reset/change-email silently no-op on a taken/unknown email instead of erroring, to avoid account enumeration - the check-then-act race this creates is handled by catching `IntegrityError` against a unique constraint, so the earlier check is a fast path rather than the guarantee.
- **oauth/** - Google + GitHub social login/linking via `authlib`. See [Linking OAuth accounts](#linking-oauth-accounts).
- **billing/** - Stripe subscriptions. See [Billing (Stripe)](#5-billing-stripe).

### frontend/

Serves the public marketing pages and the logged-in app from one origin, so header auth state, the API client, and the CSRF handling exist once.

The marketing pages sit at the top level (`/`, `/pricing`) and render server-side, so search engines and social-media unfurlers see fully-rendered content. Everything else is grouped by the layout it needs, using route groups that don't appear in the URL:

- **`(app)/`** - `/panel`, `/account/*`. Header plus a `RequireAuth` guard.
- **`(auth)/`** - `/login`, `/register`. Centered shell plus a `RequireAnonymous` guard.
- **`(action)/`** - bare pages reached via emailed links or Stripe redirects: confirmations (`register/confirm/[token]` and friends), `checkout/return`, `portal/return`. No guard, since the visitor may well be logged out.

Every request to backend goes through one `fetch` wrapper (`lib/api.ts`) that primes the CSRF cookie before unsafe methods and throws a typed `ApiError` on non-OK responses. Requests use relative `/api/...` paths, so they're same-origin in both dev and production and the session cookie needs no CORS handling.

### caddy/

Reverse proxy, the single entrypoint in production. `Caddyfile` routes `/api/*` and `/admin/*` to the backend and everything else to the frontend container. It serves no static files itself - the frontend runs as its own container (`output: "standalone"`).

## 4. Accounts and authentication

Session-cookie auth (Django's default session framework, DB-backed). No token-based auth, no separate refresh/access token dance - the frontend relies on the browser sending the session cookie automatically.

The session model subclasses `AbstractBaseSession` to add an indexed user foreign key. Django's stock model keeps the user id inside the encoded session blob, which makes "log out everywhere" a full scan with a decode per row; denormalizing it turns revocation into a single indexed query, and deleting a user cascades to their sessions.

Emails are unique case-insensitively, enforced by a `Lower("email")` database constraint rather than application code.

### Linking OAuth accounts

`SocialAccount` links a provider identity (`provider` + `uid`) to a `User`, unique per provider+uid and one account per provider per user. The same backend view handles both "log in with X" and "link X to my already-logged-in account" - which behavior applies is decided by an `oauth_intent` value (`"login"` or `"link"`) stashed in the session right before the redirect to the provider, and read back on the callback.

Rules enforced in `backend/oauth/services.py`:

- Only a provider-verified email (`email_verified`) can ever create or link an account - an unverified email raises `UnverifiedEmailError`.
- On login, if the provider identity is already linked to a user, that's a straight sign-in. Otherwise, a verified email matching an existing user auto-links the provider to that account (so signing in with a provider lands on the account already registered by email) - unless that user already has a *different* account of the same provider linked, which can't be resolved automatically and raises `ProviderCollisionError`.
- On an explicit "link this provider to my account" action, re-linking a provider that's already linked elsewhere is refused outright (`AccountAlreadyLinkedError`) rather than silently moved, and a user can't have two accounts of the same provider (`ProviderAlreadyLinkedError`) - unlinking first is a separate, explicit action.
- Unlinking a provider is refused (`LastLoginMethodError`) if it would leave the user with no way to log in at all (no usable password and no other linked provider).

## 5. Billing (Stripe)

`Subscription` is a `OneToOneField` on `User` - no row means "never subscribed." It's never created eagerly; it only comes into existence lazily on the first Stripe touch.

The core design decision: **webhooks are treated as signals, not as data.** Stripe doesn't guarantee webhook delivery order, so trusting a webhook payload's contents risks an out-of-order delivery overwriting newer state with stale data. Instead, every subscription webhook (`customer.subscription.{created,updated,deleted}`) takes only the customer id from the payload and triggers a fresh read of the current state straight from the Stripe API for that customer, writing that. The same re-sync function backs the manual sync endpoint the frontend calls right after a checkout/portal redirect, so webhook-driven and manually-triggered updates are the same code path - one that's idempotent, which is why a duplicate delivery is wasted work rather than a correctness bug.

The billing portal (Stripe-hosted) is the only way a plan gets changed, upgraded, downgraded, or cancelled - the app never mutates a subscription directly. A user can only hold one live subscription at a time; starting a new checkout while one is already in progress or active is rejected. `canceled` and `incomplete_expired` don't block a new checkout - the latter is a terminal state (first invoice unpaid, voided after 23 hours, no further invoices ever), so it's confirmed dead.

Webhook requests are acknowledged immediately (`200`) before the actual processing (dedup check, event log, re-sync) runs, so a slow downstream sync never risks a Stripe redelivery timeout. Since Django swallows exceptions raised during response cleanup, that deferred work wraps itself in an explicit logging `try`/`except` - the difference between a missed sync being visible and being silent.

## 6. Tests

```sh
cd backend
pytest
```

145 tests, using `pytest-django`. The suite leans toward the cases that are easy to get wrong rather than coverage for its own sake: expired and reused confirmation tokens, registering an email that gets taken mid-request, OAuth identities colliding with existing accounts, unlinking a user's last login method, out-of-order and duplicate Stripe webhooks, and checkout attempts from users who already hold a live subscription.

Stripe is stubbed at the API-call boundary, so no network access or Stripe account is needed to run the suite.

## 7. License

MIT - see [LICENSE](LICENSE).
