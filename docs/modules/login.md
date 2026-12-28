# Module: Login

Backend app: `backend/apps/br_login/` · Frontend: `frontend/src/features/br-login/`, `frontend/src/auth/` · Status: see TODO.md

## Purpose
Our own login by mobile number. Website: number and password, then a code. Phone app: number and code once, then a PIN on the phone. Rules: `docs/WORKFLOW.md`, "Login rules". It is the only login (12.2, D-BR-125).

## Users and permissions
| Who | Can |
|------|-----|
| Anybody | the steps before the login is complete; the password, the code, the lock and the limits guard them |
| Signed-in person | change the own password, see and end the own devices, log out |
| Admin | the settings `br.login.*` and `br.otp.channel`; "Sign out everywhere" of a person (audit pages) |

## Entities
LoginAccount, LoginGuard, LoginTicket, LoginSession, RefreshToken, RememberedBrowser. Full columns: `docs/DATABASE.md`. Passwords are kept as Argon2 hashes; codes, tickets, cookies and tokens as HMAC.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> Password: website, later logins
  [*] --> Code: first login, forgotten password, phone app
  Password --> Code: number and password right, the code is sent
  Password --> SignedIn: remembered browser (setting new_browser)
  Code --> NewPassword: first login, forgotten password
  Code --> SignedIn: website login, phone app
  NewPassword --> SignedIn
```
Between the steps the browser holds a login ticket: 10 minutes, one use, opens nothing.

## Business rules
1. A wrong number, a wrong password, a person without a password and a person who is switched off get the same answer (`services.py::login`). "Ask for a code" answers the same for every number, and the code goes out in a background job, so the time tells nothing (`services.py::start`).
2. Codes: 6 digits, 5 minutes, one use, a new one after 60 seconds. The code belongs to its ticket, so it is no good for another kind of login, a password reset or a stock out (`services.py::confirm`).
3. Five wrong passwords or codes, counted together per number, lock the login for 15 minutes; it opens by itself. A new code or a right password does not reset the count, a finished login does. A lock does not end a session that is already open (`services_guard.py::take`).
4. Limits in ten minutes: codes per number (`br.login.codes_per_number`), tries per network address (`br.login.tries_per_address`).
5. Password: at least 8 characters, Admin 12; no common password, not the own mobile number (`services_password.py::validate`).
6. A new password after "forgotten" ends every other login, website and phone, and every remembered browser, and sends the message `br.login.password_changed`. Changing it while signed in does the same but keeps the session in use (`services.py::set_password`, `change_password`).
7. "Remember this computer" counts only with `br.login.web_otp` = `new_browser`, for `br.login.browser_days`, for this person only. The Admin always needs the code (`services_session.py::is_remembered`).
8. Website session: HttpOnly cookie `br_session`, 30 minutes without use, 10 hours in all. A request with the header `X-Background` does not count as use. Changes need the header `X-CSRFToken` with the value of the cookie `csrftoken`.
9. Phone: access token for 10 minutes, refresh token that works once and only on its own phone. An old refresh token or another phone ends the login of that phone. After `br.login.phone_days` a new code is needed (`services_session.py::renew`).
10. The audit log keeps every login, failure, lock, password set, changed or reset, remembered browser and ended device, never a password, code or token.

11. The mobile number is the login: `01XXXXXXXXX`, typed with or without +88 and in Bangla digits (`br_org/phone.py`). A person with an open login must have one, and nobody else may log in with it (`services_hrm.py`). `python manage.py list_login_numbers` lists active people without a valid number of their own.

## Pages (12.2; the final look comes in 15.2)
| Page | Route |
|---|---|
| Login: number and password, then the code | `/login` |
| First login: number, code, new password | `/login/first` |
| Forgotten password: number, code, new password | `/login/forgot` |

The web app asks `/api/v1/me/` whether somebody is signed in. After the login it returns to the page that was asked for. When the session has ended it says so on the login page. Requests the page makes on its own (unread messages) send `X-Background`.

## Integrations / adapters
| Adapter | Interface | Demo | Real |
|---------|-----------|------|--------------|
| Codes | `br_comms/otp.py` (channel, wording, sending) | mock SMS outbox, Mailpit | SMS provider, e-mail |

When the SMS cannot be sent, the login answers `sent: false`, and `code/resend/` with `channel: "email"` sends the code by e-mail. In the first login, a forgotten password and the app nobody has shown a password yet, so the answer does not tell whether the message went out; e-mail can be chosen there after 60 seconds.

## First Admin
`python manage.py set_login_password --username <name> [--mobile <number>]` asks for the password at the prompt. `--mobile` is for a person without a staff record.

## Demo
`OTP_FIXED_CODE` is one code that always works. It counts only with `DJANGO_DEBUG=true` and `BR_DEMO_MODE=true`; production refuses to start with it.
