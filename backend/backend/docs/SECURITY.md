# UNFOUND Security

## Authentication

- Passwords hashed with **bcrypt** (passlib)
- **JWT** access tokens (HS256); secret from `SECRET_KEY` env
- Roles (`user` / `moderator` / `admin`) loaded from database — never trusted from client claims alone
- Email verification flag exists but remains `false` without a configured mail provider

## Authorisation

- Public: health, catalogue list/detail, search, discover, public collection share links, submissions create
- Authenticated: saves, collections CRUD, preferences, logout, me
- Admin/moderator: submission review, brand/event status, sources, audit logs

## Private collections

Ownership checked on every private operation. Non-owners and anonymous clients receive **403**. Share links only for `visibility=public`.

## SSRF protection

`validate_url_for_fetch`:

- HTTP/HTTPS only  
- Blocks localhost, private/link-local/reserved IPs, cloud metadata hosts  
- DNS resolution checked against blocked ranges  
- Relative redirects only for safe redirect targets  

## Rate limiting

In-memory sliding window (default 120 req / 60s per client IP). No Redis required.

## Other

- CORS allowlist from `CORS_ORIGINS`  
- Parameterised SQL via SQLAlchemy  
- Pydantic validation on all bodies  
- Consistent error envelope: `{"error": {"code", "message", "details?"}}`  
- Audit log for register, login, submit, approve/reject, source enable/disable  
- No secrets in repository — use `.env.example` only  

## Operational notes

- Change `SECRET_KEY` before any shared deployment  
- Do not commit `.env`  
- Seed script is development-only fictional data  
