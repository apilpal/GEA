# Production Deployment Configuration

## Required backend environment

```env
ENVIRONMENT=production
SECRET_KEY=<strong-random-secret>
LOGIN_BYPASS_ENABLED=false
CORS_ORIGINS=["https://school.example.com","https://www.school.example.com"]
```

Replace example domains with your exact HTTPS origins.

## Production CORS rules

- Explicit HTTPS origins only.
- Wildcard and null origins are rejected.
- HTTP, localhost, and loopback origins are rejected.
- Credentials, paths, queries, and fragments are rejected.
- Invalid production CORS configuration prevents startup.

## When to use production mode

`ENVIRONMENT=production` is for a public HTTPS domain only. If the school runs the app on a LAN address (for example `192.168.x.x`), on `localhost` or over plain `http`, keep the development settings: production mode refuses to start with such origins, by design.

## Authentication safety

LOGIN_BYPASS_ENABLED must be false in production. The backend refuses to start if login bypass is enabled.

## Frontend production builds

Leave VITE_ENABLE_LOGIN_BYPASS unset or set it to false. Production builds reject enabled login bypass. CI verifies rejection and a normal successful production build.

## Known gaps

- The login cookies set in `auth.py` still use `secure=False` in the `/login` handlers. Until that is fixed (SEC-8), the access cookie can be sent over plain HTTP.
- Cookie sessions rely on `SameSite=Lax` against forged cross-site requests; a CSRF check is planned with SEC-8.

## Secrets

Never commit .env files, production secrets, or private keys. Store credentials in the deployment platform secret manager. Use a strong, unique SECRET_KEY for each production environment.
