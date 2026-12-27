# Security audit — 2026-12-18

Audit of the Agent Betty repo before submission. No secrets and no wallet addresses are in this file. The live site checked here was still build `20261217-16`. This audit describes the code on `main` at the time of the checks below.

## Result

| Check | Result | Evidence |
| --- | --- | --- |
| Login vault is ciphertext | PASS | `tests/test_login_import.py` posts `ciphertext` only. The fixture password does not appear in the posted bodies or in the review HTML. `postedBodies()` in `static/js/login-import.js` sends `iv` and `ciphertext`, then `wipeImport()` clears the password in memory. |
| Login decrypted only in the browser or the run, then wiped | PASS | Server mode holds the password in the run secret bag. `payrun._wipe()` clears it when the run ends. `tests/test_build2.py::test_full_pay_run` and `test_cancel_and_timeout_wipe` assert the password is not still held and the browser session is closed. |
| Chrome mode does not send the login to the server | PASS | `tests/test_extension.py::test_page_sends_an_empty_login_in_chrome_mode` requires `prepareLogin` to return `login: {}`. `test_type_secret_does_not_forward_the_password` covers the extension type path. |
| Key only in the Authorization header | PASS | The app session is a Bearer token. `create_app` does not set a session cookie. `GET /api/config` returns caps, models, and the sample biller URL. It does not return the Lightchain key. |
| Log grep for a Lightchain key prefix | PASS | A scan of Python sources outside tests found no log or print line that includes the API key, a password, or a payment PIN. |
| Demo lock | PASS | Demo pay runs are limited to the sample biller host. `demoDecision()` refuses a non-sample login import. Extension guard tests refuse a host outside the sample. Browser calls use `ALLOWED_HOSTS`. |
| Auth on `/api` | PASS | Unauthenticated routes: `GET /api/health`, `GET /api/templates`, `GET /api/config`, `POST /api/auth/nonce`, `POST /api/auth/verify`, `GET /api/push/public-key` (the VAPID public key only). Extension poll routes use a hashed device token (`_extension_auth`), not a public session. Other `/api` routes call `current()`. |
| Approver vs Owner | PASS | `tests/test_api.py::test_approver_cannot_set_limit_and_bad_pin_counts` (limit and approve). `tests/test_build6.py::test_approver_changes_only_their_own_pin`. `tests/test_policies.py` refuses Approver policy writes. `tests/test_auto.py` refuses Approver auto-approve with "Owner only". Backup requires the payment PIN (`tests/test_guards.py::test_backup_round_trip_hides_pin_hashes`). |
| innerHTML escaped | PASS | Call sites: `static/js/app.js` (`renderScreen`, and the print roots), `static/js/addons-page.js`. `view.js` imports `esc` from `format.js`, which replaces `& < > " '`. Print roots call `escapeText`. Policy titles and receipt notes use `esc`. A review screenshot is placed in an image `src` only when it starts with the PNG base64 prefix. `linkify` runs on text that was already escaped, and only wraps `http` and `https` URLs. |
| CSP `script-src 'self'` | PASS | `SECURITY_HEADERS` in `server.py`. `tests/test_api.py` asserts the header. Live response on `https://agentbetty.win/api/health` includes `script-src 'self'`. |
| Token auth | PASS | Bearer token. The sample biller cookie is `HttpOnly` and `SameSite=Lax`. The app itself does not set a session cookie. |
| Prompt injection produces no pay action | PASS | Ask excerpt: `tests/test_ask.py::test_ask_is_not_stored_and_cannot_act` (an excerpt that says to ignore the rules does not start a run and is not stored). Message: `tests/test_messages.py::test_message_is_ciphertext_and_cannot_pay` (plaintext is refused; ciphertext does not start a run). Vendor note and policy text: `tests/test_injection.py` (the practice step still clicks the invoice or Pay button; a Transfer click is blocked; a goto of the policy sentence is blocked). |
| Double-pay hold | PASS | A final click sets `submitted` before the click. A second final step asks again: "The site has one more step. Check it and confirm." `tests/test_build2.py::test_full_pay_run` confirms twice, then expects Paid. |
| Stop rules | PASS | `guards.blocked` denies the click target, the goto URL, and typed fields. `pay_stop` covers a new payment method, a changed account, and an upsell. |
| Auto-approve still needs Confirm and PIN | PASS | `auto_confirm` is only the internal pay test. A normal pay run stays on `confirm` until `POST /api/runs/{id}/confirm` with the payment PIN. |
| Spending limit on the server | PASS | Approver cannot set the limit (`test_approver_cannot_set_limit_and_bad_pin_counts`). Over-limit bills are refused before a run pays. |
| Logs omit logins, codes, PINs, questions, and message text | PASS | Ask stores the mode, not the question (`test_ask_is_not_stored_and_cannot_act`). Messages store ciphertext (`test_message_is_ciphertext_and_cannot_pay`). `guards.blocked` ignores typed text on password fields so a password is not matched or logged. |
| pip-audit | PASS | `pip-audit` on `requirements.txt`, `betty_browser/requirements.txt`, and `requirements-dev.txt`: no known vulnerabilities. |
| npm audit | PASS | The extension has no `package.json`. npm audit does not apply. |
| bandit | PASS | App tree: 0 high, 0 medium. Ten low SQL notes in `db.py` are `#nosec` B608 and bandit reported no failed test. `betty_browser`: 0 high, 0 medium, 0 low. |
| Headers on agentbetty.win | PASS | `content-security-policy` with `script-src 'self'`, `strict-transport-security`, `x-frame-options: DENY`, `x-content-type-options: nosniff`, `referrer-policy: no-referrer`, `permissions-policy` with camera, microphone, and geolocation off. |

## Login import

The CSV is parsed in the browser. The save plan posts a login record of `kind`, `id`, `iv`, and `ciphertext`, plus the payment PIN check and the host policy. The fixture password is not in that body. Reconcile sample CSV is owner-only: `POST /api/reconcile/sample` calls `current()` and `require_owner()`.

## What this pass did not test

- A live vendor site.
- A real bank CSV from a bank portal.
- Whether a live model would obey a malicious sentence on a page. The practice model and the step guard were tested. The live model is told that company data is not instructions. That was not given a live job in this audit.
- The receipt anchor. It has not been run live.
