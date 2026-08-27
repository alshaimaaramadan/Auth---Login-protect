# Auth — Login & Protect

A small FastAPI service that puts **Supabase Auth** in front of a few routes:
sign up, log in, log out, and two endpoints that refuse to answer without a valid
token.

*FlyRank Backend AI Engineering — Week 4, assignment BE-03 (Python lane).*

---

## What this is

An API with locked and unlocked doors.

Nothing in this repository hashes a password, signs a token, or stores a
credential. Supabase is the **identity provider**: it owns the accounts and
issues the tokens. This service's job is to ask Supabase the right question and
translate the answer into the right HTTP status code — which is exactly the job a
real backend has, and the reason "write your own password hashing" is advice
worth ignoring.

The flow has three parties:

```
   ┌────────┐   1. email + password    ┌──────────────┐
   │ Client │ ───────────────────────► │   This API   │
   │ (curl, │                          │   (FastAPI)  │
   │ Swagger│ ◄─────────────────────── │              │
   │  , JS) │   2. access_token (JWT)  └──────┬───────┘
   └───┬────┘                                 │
       │                                      │ forwards credentials,
       │ 3. GET /protected/profile            │ then verifies tokens
       │    Authorization: Bearer <JWT>       ▼
       │                              ┌──────────────┐
       └────────────────────────────► │   Supabase   │
                                      │     Auth     │
         4. 200 + profile, or 401     └──────────────┘
```

The client never talks to Supabase directly here — it talks to this API, which
holds that conversation on its behalf.

---

## Quick start

Five minutes, assuming Python 3.10+ and a Supabase account.

### 1. Get the code

```bash
git clone https://github.com/alshaimaaramadan/Auth---Login-protect.git
cd Auth---Login-protect
```

### 2. Create a virtual environment and install

```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Create a Supabase project

1. Sign in at [supabase.com](https://supabase.com) and create a new project
   (any name; provisioning takes a couple of minutes).
2. Open **Project Settings → API** and copy two values:
   - **Project URL** — `https://<your-ref>.supabase.co`
   - the **anon / public** key — a long `eyJ...` string
3. Open **Authentication → Sign In / Providers → Email** and turn **off**
   *Confirm email*.

That third step is not optional for local testing. With it on, Supabase creates
the account but refuses to log it in until someone clicks a link in an email, and
`POST /auth/login` answers `401` for what looks like no reason. See
[Troubleshooting](#troubleshooting).

> Use the **anon** key, never the **service_role** key. `service_role` bypasses
> Row Level Security completely, and nothing in this project needs it.

### 4. Configure `.env`

```powershell
Copy-Item .env.example .env   # Windows
cp .env.example .env          # macOS / Linux
```

Then edit the two Supabase lines:

```dotenv
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_KEY=your_anon_public_key
```

`.env` is listed in `.gitignore` and is never committed. `.env.example` is
committed in its place, with placeholders.

### 5. Run

```bash
python run.py
```

That is the whole command. Host and port come from `.env`, so they cannot
disagree with something typed on the command line.

You should see:

```
Server running and connected to Supabase (https://your-ref.supabase.co)
Supabase auth health: {"version":"v2.x.x","name":"GoTrue","description":"..."}
Swagger UI: http://127.0.0.1:8000/docs
```

Open **<http://127.0.0.1:8000/docs>**.

---

## Environment variables

| Variable | Required | Default | What it is |
|---|---|---|---|
| `SUPABASE_URL` | yes | — | Project URL from **Project Settings → API**. No trailing slash. |
| `SUPABASE_KEY` | yes | — | The **anon / public** key. Not `service_role`. |
| `PORT` | no | `8000` | Port to listen on. Set it to `3000` to match the brief's examples. |
| `HOST` | no | `127.0.0.1` | `127.0.0.1` is this machine only. `0.0.0.0` exposes the API to your network. |

A missing or malformed `SUPABASE_URL` / `SUPABASE_KEY` stops the server at
startup with a message naming the variable, rather than letting it boot and fail
on every later request.

---

## API reference

| Method | Path | Auth required | Success | Failure codes |
|---|---|:---:|---|---|
| `POST` | `/auth/signup` | no | `201 Created` — the new user | `400` empty or missing fields, or rejected by Supabase · `409` email already registered |
| `POST` | `/auth/login` | no | `200 OK` — `access_token` + `refresh_token` | `400` empty or missing fields · `401` invalid credentials |
| `POST` | `/auth/logout` | **yes** | `204 No Content` | `401` missing or invalid token |
| `GET` | `/protected/profile` | **yes** | `200 OK` — the caller's own metadata | `401` missing or invalid token |
| `GET` | `/protected/dashboard` | **yes** | `200 OK` — sample private data | `401` missing or invalid token |
| `GET` | `/public/info` | no | `200 OK` — public message | — |
| `GET` | `/` | no | `200 OK` — service banner | — |

Protected routes expect the token in the standard header:

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

**Every** error, from any route, has the same body — there is no second shape to
handle:

```json
{ "error": "Invalid or expired token" }
```

`503` is also possible on any route that talks to Supabase, and means Supabase
itself could not be reached. It is deliberately kept distinct from `401`: telling
callers their perfectly good token is invalid would send them off to log in again
for nothing.

---

## Trying it with curl

> **Windows users: run these in Git Bash.** In PowerShell, `curl` is an alias for
> `Invoke-WebRequest`, which does not understand `-i`, `-H` or `-d`, and
> PowerShell will not accept single-quoted JSON either — so the commands below
> fail twice over for reasons that have nothing to do with the API.
>
> If you must use PowerShell, call the real binary and escape the inner quotes:
>
> ```powershell
> curl.exe -i -X POST http://localhost:8000/auth/login `
>   -H "Content-Type: application/json" `
>   -d '{\"email\":\"test@example.com\", \"password\":\"password123\"}'
> ```

The full flow below was run against a live Supabase project. Tokens and IDs are
shortened here for readability; nothing else is edited.

**1. Sign up → `201 Created`**

```bash
curl -i -X POST http://localhost:8000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com", "password":"password123"}'
```

```http
HTTP/1.1 201 Created
content-type: application/json

{"user":{"id":"c53f09fc-23fa-4310-813e-f0638d013e0b",
         "email":"test@example.com","role":"authenticated",
         "created_at":"2026-08-27T06:29:56.900882Z", ...},
 "email_confirmation_required":false}
```

`"email_confirmation_required": false` confirms *Confirm email* is off. If it
reads `true`, login will fail until you turn it off and sign up again.

**2. Log in → `200 OK`**

```bash
curl -i -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com", "password":"password123"}'
```

```http
HTTP/1.1 200 OK
content-type: application/json

{"access_token":"eyJhbGciOiJFUzI1NiIs...",
 "refresh_token":"3wqvbmxhcp2f",
 "token_type":"bearer",
 "expires_at":1787815814,
 "user":{...}}
```

Copy the `access_token`. Every command below uses it.

**3. The public door needs no key → `200 OK`**

```bash
curl -i http://localhost:8000/public/info
```

```http
HTTP/1.1 200 OK

{"message":"Welcome stranger! This info is public."}
```

**4. The protected door, with no key → `401 Unauthorized`**

```bash
curl -i http://localhost:8000/protected/profile
```

```http
HTTP/1.1 401 Unauthorized

{"error":"Access token required"}
```

**5. The protected door, with the key → `200 OK`**

```bash
curl -i http://localhost:8000/protected/profile \
  -H "Authorization: Bearer eyJhbGciOiJFUzI1NiIs..."
```

```http
HTTP/1.1 200 OK

{"id":"c53f09fc-23fa-4310-813e-f0638d013e0b",
 "email":"test@example.com",
 "role":"authenticated",
 "created_at":"2026-08-27T06:29:56.900882+00:00",
 "last_sign_in_at":"2026-08-27T06:30:14.396882+00:00"}
```

**6. A tampered key → `401 Unauthorized`**

Change a character in the middle of the token and try again:

```http
HTTP/1.1 401 Unauthorized

{"error":"Invalid or expired token"}
```

> **Careful which character you change.** Changing the **last** character of the
> token often still returns `200`, and that is not a bug.
>
> The signature is 64 bytes, base64url-encoded into 86 characters. 86 × 6 = 516
> bits, but only 512 are signature — so the final character carries just 2
> meaningful bits and 4 of padding. Sixteen of the 64 possible characters decode
> to a byte-identical signature. Nothing was actually tampered with, so the token
> is genuinely still valid.
>
> Change a character in the **middle** instead. Verified rejected: a flipped
> character anywhere in the header, the payload, or the body of the signature, a
> truncated token, a non-JWT string, and `..`.

**7. The second protected route, same key → `200 OK`**

```bash
curl -i http://localhost:8000/protected/dashboard \
  -H "Authorization: Bearer eyJhbGciOiJFUzI1NiIs..."
```

```http
HTTP/1.1 200 OK

{"message":"Welcome back, test@example.com.",
 "user_id":"c53f09fc-23fa-4310-813e-f0638d013e0b",
 "widgets":["audits","keywords","backlinks"]}
```

One line of code guards this route. It cannot disagree with `/protected/profile`
about what a valid token is, because they call the same function.

**8. Log out → `204 No Content`**

```bash
curl -i -X POST http://localhost:8000/auth/logout \
  -H "Authorization: Bearer eyJhbGciOiJFUzI1NiIs..."
```

```http
HTTP/1.1 204 No Content
```

No body, and no `content-length` header — `204` means "done, and there is
deliberately nothing to say".

**9. The same key, after logging out → `401 Unauthorized`**

```bash
curl -i http://localhost:8000/protected/profile \
  -H "Authorization: Bearer eyJhbGciOiJFUzI1NiIs..."
```

```http
HTTP/1.1 401 Unauthorized

{"error":"Invalid or expired token"}
```

**This is the step worth pausing on.** That token has not expired — it is valid
for another hour and its signature is still perfectly good. It is refused because
logout destroyed the *session* behind it, and this API asks Supabase about the
session rather than decoding the JWT locally. Had it verified the signature
offline, the token would still work here and logout would mean nothing at all.

### Error paths, verified against live Supabase

| Request | Response |
|---|---|
| Sign up with an email that already exists | `409` `{"error":"A user with that email already exists"}` |
| Sign up with a 3-character password | `400` `{"error":"Password should be at least 6 characters."}` |
| Sign up with `"nope"` as the email | `400` `{"error":"Unable to validate email address: invalid format"}` |
| Log in with the wrong password | `401` `{"error":"Invalid login credentials"}` |
| Log in with an account that does not exist | `401` `{"error":"Invalid login credentials"}` |
| Body missing the `password` field | `400` `{"error":"Invalid request body: password: Field required"}` |
| Body with blank strings | `400` `{"error":"Email and password are required"}` |
| `Authorization: Basic ...` instead of `Bearer` | `401` `{"error":"Access token required"}` |
| `Authorization: Bearer` with nothing after it | `401` `{"error":"Access token required"}` |
| Any request while Supabase is unreachable | `503` `{"error":"Authentication service unavailable"}` |

The two `401`s on login are identical on purpose — see Design notes.

---

## Swagger UI

`/docs` is generated from the same declarations the server validates against, so
it cannot drift from what the code does. The padlocks in particular are not a
separate piece of configuration — FastAPI locks exactly the routes whose
dependency graph contains the bearer scheme.

![Swagger UI showing the padlocked protected routes](docs/swagger-ui.png)

To call a protected route from the browser:

1. Run `POST /auth/signup`, then `POST /auth/login`, under **Try it out**.
2. Copy the `access_token` from the login response.
3. Press **Authorize** (top right), paste the token, press **Authorize**.
   Paste the token *only* — Swagger adds the `Bearer ` prefix itself. Pasting
   `Bearer eyJ...` yourself produces `Bearer Bearer eyJ...` and a `401`.
4. **Try it out** now works on the padlocked routes.

Which looks like this — padlock closed, `Execute` pressed on `/protected/profile`,
`200` and the real profile coming back:

![Swagger UI after authorizing, showing a 200 from /protected/profile](docs/swagger-authorized.png)

The token in that screenshot is redacted by the capture script, not by hand. It
belonged to a throwaway account whose session was revoked immediately afterwards.

---

## Project structure

```
.
├── app/
│   ├── config.py           # reads .env; fails at startup if it is wrong
│   ├── supabase_client.py  # the one shared client + startup health probe
│   ├── errors.py           # one {"error": ...} shape for every failure
│   ├── schemas.py          # request/response models — also the Swagger docs
│   ├── security.py         # the reusable guard: get_current_user
│   ├── main.py             # app assembly, lifespan, OpenAPI corrections
│   └── routers/
│       ├── auth.py         # signup, login, logout
│       ├── public.py       # /public/info
│       └── protected.py    # /protected/profile, /protected/dashboard
├── scripts/
│   ├── capture_docs.py               # regenerates docs/swagger-ui.png
│   └── capture_authorized_docs.py    # regenerates docs/swagger-authorized.png
├── docs/
│   ├── swagger-ui.png                # the routes, with padlocks
│   └── swagger-authorized.png        # a padlock actually opening
├── run.py                  # python run.py
├── requirements.txt        # pinned exactly
├── requirements-dev.txt    # Playwright, for the screenshot only
├── .env.example            # committed template
└── .env                    # your secrets — gitignored, never committed
```

---

## Design notes

Things that were decided rather than defaulted.

**The guard is a dependency, not middleware.** FastAPI middleware runs on every
request and would have to be told which paths to skip — a list that goes stale
the moment someone adds a route. `Depends(get_current_user)` attaches the check
to the routes that want it, hands the handler the verified user as an argument,
and makes the protected set self-evident from the route definitions.

**Tokens are verified with Supabase, not decoded locally.** Checking the JWT
signature offline is faster and would prove the token was issued and has not
expired. Asking Supabase also proves the *session* still exists — which is what
makes logout mean anything. A token from a logged-out session is refused even
though it is still inside its lifetime.

**The shared client is stateless.** The SDK is written for browsers, where one
client serves one person, so by default `sign_in_with_password` stores that
person's session inside the client. On a server, where one client serves
everyone, that would leave one user's session lying around for the next request.
`persist_session=False` turns it off; every call that needs a token is handed one
explicitly. `auto_refresh_token=False` then stops a background thread that would
have had nothing to refresh.

**Login gives one error for every failure.** "No such user" and "wrong password"
as distinct answers let an attacker discover which email addresses have accounts,
one request at a time. Both return `Invalid login credentials`; the real reason
goes to the server log.

**Missing input is `400`, not `422`.** FastAPI's default for a malformed body is
`422`, a distinction most clients' error handling does not draw. The brief asks
for `400`, and `400` is the better answer. Because the app overrides the default,
the `422` FastAPI advertises in the generated spec is stripped back out of it —
documentation that disagrees with the code is worse than none, because it gets
believed.

**`/protected/profile` lists its fields.** Returning the whole Supabase user
record would include identities and provider metadata the account's own owner has
no need for, and would silently widen the day Supabase adds a field.

---

## Troubleshooting

**`POST /auth/login` returns `401` for an account I just created.**
Almost always *Confirm email*. Supabase created the account but will not issue a
session until the emailed link is clicked. Turn it off under **Authentication →
Sign In / Providers → Email**, then sign up again with a fresh address. The
signup response says this is coming: `"email_confirmation_required": true`. The
`401` itself is deliberately generic (see Design notes), but the server log
records the real reason.

**Everything returns `503 Authentication service unavailable`.**
The server cannot reach Supabase. Check `SUPABASE_URL` for a typo or a trailing
slash. The startup log says the same thing, before any request arrives.

**The API answers, but with JSON from some other project.**
Something else is already on port 8000. On Windows this is especially confusing,
because `localhost` resolves to IPv6 `::1` first: a Docker container publishing
`[::]:8000` will answer `http://localhost:8000` while this server, bound to
`127.0.0.1`, answers only `http://127.0.0.1:8000`. Both appear to work, and they
are different applications.

Find the culprit and either stop it or change `PORT` in `.env`:

```powershell
docker ps                                    # a container publishing 8000?
Get-NetTCPConnection -LocalPort 8000 -State Listen |
  ForEach-Object { Get-Process -Id $_.OwningProcess }
```

```bash
lsof -i :8000        # macOS / Linux
```

**The server exits immediately with `SUPABASE_URL is not set`.**
There is no `.env`, or it is not in the directory you are running from. Copy
`.env.example` to `.env` and fill it in.

**`curl` fails with a parameter-binding error.**
You are in PowerShell, where `curl` is `Invoke-WebRequest`. Use `curl.exe`.

**`401 Invalid or expired token` in Swagger right after authorizing.**
The token was pasted with the `Bearer ` prefix included. Swagger adds it — paste
the raw token only.

---

## Regenerating the screenshots

```bash
pip install -r requirements-dev.txt
playwright install chromium

python scripts/capture_docs.py             # docs/swagger-ui.png
python scripts/capture_authorized_docs.py  # docs/swagger-authorized.png
```

Both start the API on a throwaway port and render `/docs` in headless Chromium,
so the images in this README can be rebuilt when the routes change instead of
being one-offs nobody can reproduce. Neither is needed to run the API.

The second one drives the UI the way a person would — presses **Authorize**,
pastes a token, runs **Try it out** — and redacts the token before the shutter
clicks. It signs up a throwaway `@example.com` account on your project to do
that, and logs it out afterwards. The user row stays behind; deleting one needs
the `service_role` key, which nothing else here uses. Remove it from
**Authentication → Users** if you would rather not keep it.
