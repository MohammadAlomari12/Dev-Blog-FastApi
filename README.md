
# Dev Blog FastAPI

## Authentication and moderation

- `POST /auth/register` accepts `username`, `password`, `name`, and `role`
  (`user` or `author`). Both account types start as `pending`.
- User registrations are stored as `User` records. Author registrations are
  stored as pending `Author` records; approving one activates that same record.
  Approving a User never creates or promotes an Author.
- `GET /accounts/users` remains User-only. Author dashboards should use
  `GET /accounts`, which returns `account_type`, `id`, `username`,
  `display_name`, and `status` for both account models.
- Authenticated clients can query `GET /auth/capabilities`; it returns
  `{"can_create_post": true}` for approved Authors and `false` for approved
  Users. Unauthenticated requests receive `401`.
- Combined moderation actions use
  `/accounts/{account_type}/{username}/approve`,
  `/accounts/{account_type}/{username}/reject`, and
  `DELETE /accounts/{account_type}/{username}`. A username must be unique
  across both account tables.
- Only an approved Admin can moderate User and Author accounts. Normal Users
  and Authors cannot access account-management endpoints.
- Admin accounts authenticate through the same `/auth/login` endpoint and use
  the same cookie/Bearer token session validation as other accounts. Admin
  registration remains unavailable; create the initial Admin separately.
- Login returns `204 No Content` and sets an HttpOnly `access_token` cookie
  (`Path=/`, `SameSite=Lax`). The Next.js server should forward the backend's
  `Set-Cookie` header on login and logout, and forward the cookie to FastAPI on
  protected requests. Set `COOKIE_SECURE=true` in production.
- Logout clears the cookie and revokes the current token generation for that
  account. This invalidates all access tokens issued at that generation.

Apply database migrations before running the updated backend:

```powershell
alembic upgrade head
```

Run the focused backend tests with:

```powershell
$env:APP_HOST = "127.0.0.1"
$env:APP_PORT = "8000"
$env:DATABASE_URL = "postgresql+psycopg://test:test@127.0.0.1:5432/test"
$env:SECRET_KEY = "test-only-secret-key-with-at-least-thirty-two-characters"
.venv\Scripts\python.exe -m pytest tests\test_auth_seed.py -q
```
# Dev-Blog-fastapt
