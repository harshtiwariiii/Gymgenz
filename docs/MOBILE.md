# GymFlow phone apps: the plan

Nothing here is built yet, on purpose: the website and installable web app come first, and store apps start after the pilot with local gyms. This is what the API and website already provide for store apps, and the steps to ship them.

## Approach

**Phase 1, now: the installable web app (PWA).** Android users tap *Add to home screen*; the manifest, icons, offline page and service worker are in place. No store review, same code as the website. Most small-city members are on Android, where this works well.

**Phase 2: store apps with Capacitor.** Wrap the existing Next.js screens in a native shell (one codebase, Android first, then iOS). Reasons:
- The screens, English/Hindi text and API client already exist; Expo/React Native would mean rewriting every screen.
- Capacitor gives the native pieces the PWA lacks: push notifications, the camera for QR scanning at the desk, and a Play Store listing owners can find.

Switch to React Native only if the Capacitor app proves too slow on low-end phones.

## What the API already supports

| Need | Endpoint | Notes |
|---|---|---|
| Sign in | `POST /api/v1/auth/login` without `X-Requested-With` | Returns `access_token` and `refresh_token` in the body (no cookies) |
| Stay signed in | `POST /api/v1/auth/refresh` with `{"refresh_token": …}` | **Rotates**: always store the new refresh token. Reusing an old one after 20 s signs the user out everywhere ([ADR 0006](adr/0006-refresh-token-rotation.md)) |
| Calls | `Authorization: Bearer <access>` | Access tokens last 30 minutes |
| Force updates | `GET /api/v1/public/meta` | `min_app_version`, `latest_app_version`; below the minimum, show "Update from the store" and stop |
| Push | `POST /api/v1/me/devices` `{platform, push_token, app_version}` | Any signed-in role. `DELETE /me/devices/{id}` on sign-out. Erasure deletes devices |
| Forgot password | `POST /auth/forgot-password`, link opens `APP_BASE_URL/reset-password?token=…` | Add an Android App Link / iOS Universal Link for that path so it opens the app |
| Delete account | In app: *My account → Ask the gym to delete my data*; on the web: `/delete-account` | Both are store requirements |

Set `MIN_APP_VERSION` and `LATEST_APP_VERSION` on the API when releasing.

## Steps

1. `npm i @capacitor/core @capacitor/cli @capacitor/android` in `Frontend`; `npx cap init GymFlow in.gymflow.app`.
2. The app talks to the hosted API, not a local server: build the screens with `NEXT_PUBLIC_API_BASE_URL=https://api.<domain>/api/v1`. Signed-in screens are client-rendered already; use `output: "export"` for the app build only (the dynamic `/invoices/[id]` page becomes a client route reading the id from the URL).
3. Token storage: keep tokens in the platform keystore (`@capacitor/preferences` is not encrypted; use a secure-storage plugin). Add a small adapter in `lib/api.ts`: cookies on the web, bearer + secure storage in the app.
4. Push: Firebase Cloud Messaging on Android (APNs through FCM on iOS). Register on sign-in with `/me/devices`. Sending pushes from the daily job is a new backend task: send renewal reminders as push to members with a device, WhatsApp link otherwise.
5. Camera QR scan at the desk with a barcode plugin; the web build keeps typed/USB-scanner input. Note `Permissions-Policy: camera=()` in `next.config.mjs` blocks the camera on the website; change it to `camera=(self)` if web scanning is added.
6. CORS: Capacitor serves from `capacitor://localhost` (iOS) and `https://localhost` (Android); add both to `CORS_ORIGINS`.
7. Icons and splash: reuse `Frontend/public/icons` (512 px and maskable). `python scripts/make_icons.py` redraws them.

## Store checklist

- [ ] Google Play developer account (one-time fee) and Apple Developer Program (yearly), in the business's name.
- [ ] Privacy policy URL: `https://<domain>/privacy`. Account deletion URL: `https://<domain>/delete-account`.
- [ ] Play *Data safety* form: personal info (name, phone, email), health and fitness (food logs, body weight, workouts), financial info (payment history), app activity; encrypted in transit; users can request deletion; not sold or shared for ads.
- [ ] Apple privacy labels with the same answers; "Sign in with Apple" is not required because the app uses only gym-issued email logins.
- [ ] Health disclaimer in the listing and in the app: calorie and strength numbers are estimates, not medical advice.
- [ ] Demo account for reviewers (a member login on a test gym), never a real gym's data.
- [ ] Screenshots in English and Hindi; Hindi store listing.
- [ ] Content rating questionnaire; target audience 18+ (members under 18 need guardian consent, see the privacy policy).
- [ ] Release: internal testing track first, then a staged rollout. Raise `MIN_APP_VERSION` only after the new version is live in both stores.
