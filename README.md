# NOTIVA V7 — Live database, login & dynamic UPI QR

A Python 3.11+ / SQLite storefront and admin console. Install Python dependencies with `python -m pip install -r requirements.txt`. The existing sky-blue glass UI, platform grid, How It Works guide and bottom navigation are retained. The frontend is no longer a standalone demo: it needs this server.

## Start locally

Extract the ZIP, open a terminal in the extracted `notiva_v7` folder, and run:

```sh
python -m pip install -r requirements.txt
export NOTIVA_ADMIN_EMAIL='your-admin-email@example.com'
export NOTIVA_ADMIN_PASSWORD='replace-with-a-long-unique-password'
export NOTIVA_SECURE_COOKIE=0
python server.py
```

On Windows PowerShell use `$env:NOTIVA_ADMIN_EMAIL='...'` and similarly for the other environment variables. Open `http://localhost:8080` for the storefront or `http://localhost:8080/admin` for administration. The example credentials are placeholders; set your own before starting. Credentials initialize the first admin only, not on every restart. Do not share them. The database lives at `data/notiva.sqlite3` unless `NOTIVA_DB` is set.

## Configure in the admin panel

1. Sign in using your newly configured administrator email/password.
2. In Settings enter the provider's HTTPS API URL and API key. Save settings, then select **Sync provider services**. The standard form-encoded API expects `key`, `action=services`, `action=add` (service, link, quantity), and `action=status` (order). Only `Default` type services can be ordered. Provider-specific parameters, recurring orders, drip-feed, refunds for partial delivery and non-default types require an adapter. Import again when provider prices change; import is manual.
3. Enter the provider currency to INR multiplier (1 for INR; enter a current conversion factor if the API uses another currency). Set your percentage markup and optional fixed ₹ per 1,000. Example: provider rate ₹10/1,000, 20% markup, ₹2 extra = ₹14/1,000. This is markup on cost, not gross margin. Customers see rates low-to-high. In Services, change an individual name, disable services or set a fixed selling-rate override. A fixed override can be below cost: check it before saving.
4. Enter your actual UPI ID and payee name to enable server-generated amount-specific QR codes, enter your phone number with country code and support email, update the brand and banner. Save settings.
5. Publish notifications from Broadcast. Online storefronts poll the server every 5 seconds while visible; these are in-app notifications, not operating-system push notifications.
6. Customer creates an account, enters an amount between ₹10 and ₹100,000, generates an exact-amount UPI QR, pays and submits the UTR, screenshot, or both. Check the actual credited amount and transaction ID independently in your bank account before approving. The backend credits a verified deposit once. There is no automatic UPI verification.
7. Customers select services, check server-calculated price, and submit. Orders reserve wallet funds and call the provider. Explicit provider rejection refunds the wallet. Ambiguous network failure is marked Needs review, not automatically retried. Confirm provider records before assigning a provider order ID or issuing a manual refund. Customer can refresh provider status in History. Submitted orders do not automatically refund based on later provider status; reconcile separately.

## Deploy

Use a Python-capable server or container host with persistent storage, not a static-only HTML host. Set `NOTIVA_ADMIN_EMAIL`, `NOTIVA_ADMIN_PASSWORD`, `NOTIVA_SECURE_COOKIE=1` and optionally `PORT`/`NOTIVA_DB` as environment variables. Run `python server.py` behind an HTTPS reverse proxy. Configure a persistent volume for `data/`, backups, request size/time limits and login rate limits. Point your domain to the host following its DNS instructions. Dockerfile included for an optional container deployment. Do not expose the database directory or place API keys inside the frontend. The API key is stored in the private database, not returned to clients; protect the filesystem and backups. It is not encrypted at rest by this application. The built-in server is intended for development/small deployments behind a reverse proxy; production hardening, email verification/password resets, abuse protection, monitoring and a security review are recommended before accepting money. Use only services that you are authorized to resell and that comply with platform terms.

## Files

- `public/index.html` — customer UI
- `public/admin.html` — administration UI
- `server.py` — backend and database initialization
- `test_backend.py` — integration test using a simulated provider
- `Dockerfile` — optional container packaging

Run `python test_backend.py` to verify authentication, service import, markup, sorting, deposits, duplicate approval blocking, server quote checks, idempotent order submission, provider status, notifications and catalog overrides. No live API credentials or payment recipient are included. The actual provider must be tested with its own documentation and credentials before accepting real orders.


## Telegram alerts and payment proof

1. Create a bot through Telegram's official @BotFather, then open your bot in Telegram and tap Start.
2. Obtain the numeric ID of your private chat. For example, call Telegram's Bot API `getUpdates` locally with your token after sending the bot a message; read `message.chat.id`. Do not share the token or use third-party token-checking websites. A bot token alone does not identify the destination chat.
3. In `/admin` → Settings, enter the bot token and chat ID, save settings, then tap **Test Telegram**. Check your private Telegram chat for the test message. A blank token field preserves the saved token. Disconnect Telegram clears both settings.
4. New registrations, payment requests and newly submitted local orders enqueue alerts in the same database transaction as the event. Orders are alerted when funds are reserved, before the provider outcome is known; see the admin order list for the final status. A screenshot, if provided, is attached as an original image document. Messages contain user IDs and order details, not passwords or provider keys.
5. The single running Python server processes the durable queue every few seconds, retries failures with increasing delays (up to 12 attempts), and reports sent/pending/failed counts on the admin dashboard. Retry alerts requeues unsent messages. Telegram outages can delay delivery; duplicate notifications are possible if Telegram accepts an alert but the server loses the response. Events before Telegram is configured are not queued. Do not change the destination chat while old sensitive notifications are pending. Run only one server process against the database to avoid competing queue workers.
6. The wallet accepts PNG/JPEG/WebP proof up to 1.4 MB or a transaction reference, or both. Admins can view proof in Deposits. Repeated UTRs and byte-identical screenshots are blocked; this does not detect edited images or different screenshots of the same transfer. Verify the actual bank credit and canonical transaction reference before approving each deposit. No automatic wallet credit is granted based on an image or UTR alone. Approval credits the wallet once.
7. The database automatically adds new columns/tables on startup, so a V5 database can be retained. Back up the original database before upgrading. No existing database, bot token, or customer details are included in this ZIP.

Payment proofs can contain personal information. Restrict the Telegram destination to authorized staff in a private chat, protect your database/backups, and establish a retention/deletion policy before launch. Screenshots and tokens are stored in the private database (not encrypted at rest by this app); Telegram receives the proof as disclosed in the wallet form. The admin token is never returned by the dashboard API. Use HTTPS in production. Telegram notifications were tested with a simulated sender, not a live bot. Run Test Telegram with your real credentials after deployment. Browser JavaScript syntax was checked; physical device rendering was not tested.

## V7 live data and login

- Email/password registration (Gmail or another email provider); optional phone number. Phone and email ownership are not verified; no SMS OTP, Google OAuth, or password recovery is included. Guest browsing requires no account; payment and orders require sign-in.
- Account data, payment proofs, balances, catalog, broadcasts, notification read state and orders persist in the server SQLite database. The browser uses an HttpOnly session cookie and in-memory view state only, not localStorage. Guest read markers and theme choices are temporary.
- Visible storefronts poll the backend every five seconds. This is near-real-time polling, not WebSocket push. Admin records use the Refresh data button. Provider order status must be refreshed explicitly.
- Enter UPI ID and recipient name in admin Settings. QR codes are generated on the server using `upi://pay` with INR and the chosen amount. Legacy uploaded QR images are not used for dynamic payment. The UPI app determines actual payment behavior; some apps may allow edits. Verify recipient, reference and actual amount in your bank before approving.
- Existing V6 SQLite databases are migrated in place at startup. Back up first. Use a persistent data volume, HTTPS and your own configured credentials. Do not put the database in a public directory.
- Tests use a simulated provider and Telegram sender; actual UPI scanning, bank transfers, deployment and physical-phone UI are not verified.
