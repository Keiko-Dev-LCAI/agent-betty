# Agent Betty

Agent Betty is an open-source AI office manager for small businesses. She pays bills after your OK, watches for trouble, keeps the records, papers, and calendar, answers questions about your bills, and works with other AI agents. She has her own helpers for your website, social posts, and stock. A person approves every payment and every post. You run your own copy, and you can add to her.

The public demo is pretend money. No real payment is made. The costs below are for a copy you run yourself.

**You run your own copy, and you pay for and set up your own services. Agent Betty (and its maker) never pays for them, never holds your keys, logins or money.**

- **Lightchain AI:** your own Lightchain API key, with LCAI prepaid from your wallet. On 2026-12-15 the fee was 0.05 LCAI per job. One sample payment on 2026-12-16 used 3 jobs (0.15 LCAI). Today's fee is not copied here. Set a spend cap on the key.
- **Server:** your own Railway account (Hobby is $5 a month and includes $5 of use, read on 2026-12-23; one measurement on 2026-12-17 was about $6.70 a month of use, so a copy that size costs a little over $5), or Docker on your own computer for $0 hosting.
- **Chrome mode (preview):** free. It runs on your own computer.
- **Optional extras you add yourself later** (any outside service an add-on needs, e.g. a search API key): your own account and key, set in your own .env. None are needed for bill pay.
- **The demo at agentbetty.win** is sample data on the maker's key with a small daily cap. It's for trying, not for running a business.

One measurement, read on 2026-12-17 from a 7-day Railway estimate: the browser was about 549 MB, about $5.40 a month at that size, and the app was about 131 MB, about $1.30 a month. Together that is about $6.70 a month of usage.

Agent Betty is open-source software a business runs itself. This build (20261225-13) includes wallet sign-in, an encrypted vault, Owner and Approver, bills, approvals, receipts, a spreadsheet, a calendar, rule alerts, Pay now, papers, reports, and helpers. Papers on a copy you run yourself stay in drawers, locked in the browser before they are saved. The public demo shows sample papers only and does not keep a paper you add. A poor scan or handwriting may need a few words added. Betty can miss a line. Bills, vendors, logins, and notes are encrypted in the browser. Invoices from other AI agents and pay-run details are kept on the server so Betty can work. It does not hold anyone's money. Office workbook files stay on the computer that connects the folder. The server does not store the sheets. Ask sends the matching rows to the AI service. A pay run, a form, an approval, and a saved pay site also send the plaintext named in [SECURITY.md](/SECURITY.md).

Bill terms stored on the server are: business_id, bill_id, rev, amount_cents, terms_digest, vendor_id, due_date. The due date is kept for the duplicate-bill window and the auto-approve reminder. The terms digest is an HMAC under a key derived from the business vault key. It covers the payee, the invoice key, the pay-site host, and an account fingerprint. The server cannot read those four back. An approval promise stores the amount and that digest. A pay run holds the payee and the invoice in memory so Betty can type them, and does not write them into a table. Other plaintext the server keeps: ids, wallet addresses, roles, public keys, wrapped keys, timestamps, spending limits, PIN hashes, lockout counters, activity action codes and target ids, vendor pay fingerprints, and invoices another agent sent (invoice number, amount, pay-to, and status).

Pay now drives Betty's browser for one approved bill. The login is decrypted in server memory only for that run, then wiped. The demo at agentbetty.win is pretend money. No real payment is made. It runs real Lightchain AIVM jobs on mistral-small:24b and has a daily budget. A real pay run there can only pay the sample biller with the sample login. Paying another agent, a supplier in LCAI, a truck check, and a calendar link are practice and do not pay.

## What it costs to run

No subscription to us, and no share of payments. Betty's makers never charge you or hold your money. Trying this demo does not charge you a fee. The receipt stamp is practice here. Nothing is written to Lightchain and nothing is paid. Agent Betty is MIT open-source software. On a copy you run yourself, you pay your own hosting and your own Lightchain AI jobs. The receipt stamp is optional. The wallet pays a small Lightchain network fee. The public demo does not make a real payment.

### 1. Hosting: pick one

- Your own computer with Docker: $0 for hosting. Betty only works while that computer is on.
- Railway Hobby plan: $5/month, which includes $5 of usage. You pay more only if your copy uses more than $5 in a month. Railway's usage prices, read on 2026-12-23: RAM $10 per GB per month, CPU $20 per vCPU per month, volume storage $0.15 per GB per month, outbound data $0.05 per GB. A 7-day Railway estimate read on 2026-12-17 measured the browser at about 549 MB (about $5.40 a month at that size) and the app at about 131 MB (about $1.30 a month). Together that is about $6.70 a month of usage, a little over the $5 of usage included in Hobby. The authors pay nothing for other people's copies. Every self-hoster pays their own hosting and their own LCAI.
- Railway Free plan: $0, for small apps that can sleep when idle, with $5 of free usage a month and a 0.5 GB RAM limit per service. Not tested with Agent Betty yet. The browser service may need more memory than that, and a sleeping copy is slow to wake. Use Hobby if Free doesn't work.

### 2. AI jobs (Lightchain LCAI, from your own key)

- Each AI job costs a flat fee per model, paid in LCAI from your own prepaid key. A job no worker answers is refunded.
- Fees per job on 2026-12-15, from the Lightchain fee list: 0.05, 0.06, 0.04, and 0.08 LCAI. Today's fee was not read on 2026-12-23, so it is not shown as a current price. Check the LCAI price on its own. This page does not convert LCAI to dollars. The live list is https://lightscan.app/ai.
- One sample payment on 2026-12-16 used 3 jobs and 0.15 LCAI on mistral-small:24b (the published 0.05 LCAI fee). Proof: AIVM job 209345 (https://lightscan.app/ai/jobs/209345). Check lightscan.app/ai for today's fees.
- Set a spend cap on your key so it can never spend more than you allow.

### 3. Nothing else

No per-user fee, no percentage of payments. Your bank or vendor may charge their own fees, the same as when you pay them yourself.

## Proof

Latest live check: sample bill ND-1042 paid on https://agentbetty.win, build 20261225-13, on 2026-12-27. Three jobs on mistral-small:24b: [247269](https://lightscan.app/ai/jobs/247269), [247272](https://lightscan.app/ai/jobs/247272), and [247273](https://lightscan.app/ai/jobs/247273). Two Ask Betty jobs on gemma4:26b: [247275](https://lightscan.app/ai/jobs/247275) and [247277](https://lightscan.app/ai/jobs/247277).

Real payments to other AI agents, from a test wallet on 2026-12-19: 0.02 USDC on Base to an outside checking agent, and 0.5 LCAI on Lightchain to the sample supplier's agent. A fingerprint of a receipt was saved on Lightchain the same day. In the public demo, paying other agents and the receipt stamp are practice only.

An earlier sample payment, in detail:

Server-mode sample payment of bill ND-1042 on https://agentbetty.win, build 20261219-6, 2026-12-19 10:14–10:15 UTC. Three jobs on mistral-small:24b, each Completed, 0.05 LCAI each (0.15 LCAI):

- https://lightscan.app/ai/jobs/217504
- https://lightscan.app/ai/jobs/217506
- https://lightscan.app/ai/jobs/217508

The server marked the bill Paid. Confirmation SB-9DC7187B, paid date 2026-12-19, amount $12.00. Run 71d66b1006c643099b0242582d798bc0 counted 1 approval and 1 PIN. The on-screen PAID IN FULL stamp was not captured. An earlier server-mode sample payment on build 20261218-1 used jobs 216302, 216304, and 216306. An earlier one on 2026-12-16 used jobs 209345, 209346, and 209348 (0.15 LCAI). The receipt-anchor transaction cost was not measured.

## How Agent Betty uses your Lightchain key

1. You sign in with your wallet on Lightchain's developer page, once.
2. You mint an API key with a spend cap, so it can never spend more than you allow.
3. You prepay LCAI to your wallet's API balance. Each AI job costs a flat fee per model, and a job no worker answers is refunded.
4. You paste the key into your copy's settings (`LIGHTCHAIN_API_KEY`). Your Agent Betty server holds only that key, never your wallet, its private key, or its seed phrase. You can revoke the key or lower its cap any time.
5. Each request names its model. The defaults are `mistral-small:24b` for pay, read, review, and chat. The pay model must be one of `mistral-small:24b` or `qwen3.6:27b`. You can change the model per job in Settings. Saving that change needs the payment PIN.

Proof on Lightchain mainnet (2026-12-15): API jobs 206014 (mistral-small:24b, 58 s) and 206017 (qwen3.6:27b, 47 s) returned clean JSON answers. Website test: on a test bill-pay site mistral-small:24b and qwen3.6:27b passed 3/3, qwen3-vl:30b 2/2, gpt-oss:20b 0/3.

Those numbers are earlier mainnet tests. `gpt-oss:20b` is not offered for paying until a pay test passes. Settings → Run pay test runs three pay runs on the sample bill. Three passes unlock that model for this business. In practice mode the same button runs the practice AI and says "Practice mode: this doesn't unlock real models". It does not unlock a live model. The demo runs real AIVM jobs when a key is set and stays inside a daily budget. Pretend money. No real payment is made. A real pay run there can only pay the sample biller. Other money actions are practice. With no key, Settings → Test my Lightchain key shows "No Lightchain key set yet. Add LIGHTCHAIN_API_KEY to your .env" and makes no call.

Quickstart for a key: https://docs.lightchain.ai/docs/developer-api/quickstart

## Chrome mode

Chrome mode is a preview. It is not in the Chrome Web Store.

- Desktop Chrome, Edge, or Brave only. Phones can approve, but the pay run needs a computer with Chrome open.
- Unpacked install: open `chrome://extensions`, turn on Developer mode, then Load unpacked and pick the `extension` folder. A self-hosted copy sets its origin on the extension's options page and adds that origin to `externally_connectable` before loading.
- The computer must be on, and Chrome must be open. Logins stay in that browser. They are not sent to the server in Chrome mode.
- Unproven on real banks. On a copy you run yourself, a vendor set to My Chrome opens that site in your browser. This demo does not open real vendor or bank sites. Pay now on the demo sample stays on the sample biller.
- Free to run. It uses your own browser.
- If your Chrome is offline, the bill waits ("Waiting for your Chrome") unless that vendor is set to Betty's server browser.

Connect it from Settings, Betty & AI, with the Owner's payment PIN. Revoke a browser from the same page.

## Import your saved logins

Logins, then Import logins. The Owner picks a CSV from Chrome, Edge, Firefox, Bitwarden, 1Password, or LastPass. Your file is read only in this browser. Only the logins you tick are saved, locked with your wallet. Delete the exported file from your computer after this. It has all your passwords in plain text.

A bank login stays read-only until you choose Allow paying from this bank login. The demo will not save a real login. Try with a sample file shows the review screen.

## What this build does

- Wallet sign-in, an idle lock (5 minutes until the Owner raises the business max), and log off. Log off keeps the login PIN on this computer. Remove this computer wipes it.
- Two PINs. The login PIN stays on this device for the person who set it. The payment PIN is checked on the server.
- Encrypted vendors, bills, logins, receipts, and history.
- Owner and Approver. The Owner invites, removes, and re-keys. An Approver can see bills, request payment, approve, and Pay now within the spending limit.
- A PAID IN FULL stamp, print, and a spreadsheet with Excel and CSV export.
- Alerts from rules in the app, not from a model.
- The first-run notice. Continue stays off until every box is ticked.
- Reconcile. Upload a bank CSV or OFX, or fetch the sample bank activity. Dates can be ISO, YYYYMMDD, MM/DD/YYYY, M/D/YY, or "Dec 18, 2026". Headers are matched by the words in them, and a headerless file is split by what each column looks like. Commas, semicolons, and tabs all work. A unique amount and date inside the Owner's window (default 5 days, 0 to 30) is Suggested. A payee word or invoice number makes it Likely. You confirm either one. Deposits are listed apart and are not part of the difference. The result is encrypted for that business. The sample fetch is read-only and does not call the AI.
- Ask Betty. Every data question includes a dollar summary computed in the browser: open total, overdue, due in 7 days, paid this month, and the top open vendors. Bill lines include the due date, the dollar amount, and the vendor. It cannot pay, approve, delete, send, transfer, or mark a bill paid.
- Biller autopay. Betty checks the biller's site and marks the bill paid when the charge goes through.
- Three ready helpers, web, social, and inventory, and a staff meeting. See [Helpers](#helpers).
- Fill a form. Betty reads a supplier's form and asks for what is missing.
- A calendar, reports, contacts, notes, team messages, and Rules & Policies.
- Papers: drawers for leases, contracts, insurance, taxes, and more, with a list of what ends soon.
- Letter drafts for a dispute or a late payment. You copy and send them. Betty does not.
- An Easy page with four big buttons, and an In a hurry page to print for the wall.
- Real vendor sites are not tested yet. The demo pays only the built-in sample biller.

## Verified on Lightchain

Betty pays on the biller's own website, so the payment itself has no blockchain record. After each payment, Agent Betty hashes the saved receipt and can write that hash to Lightchain. That proves this receipt existed on that date and has not been changed since. It does not prove the bank moved the money: the vendor's confirmation number and the bank statement do that.

The hash is SHA-256 of a canonical JSON receipt plus a random salt. The salt and the JSON stay inside the encrypted receipt. Only the hash is written on chain, as a 0-value transaction from your own wallet to itself. The data starts with `AGENTBETTY1`, then the 32-byte hash, then the job id. No contract is deployed, and the server never holds a private key.

The receipt stamp is off until the Owner turns it on in Settings. That change needs the payment PIN. On a copy you run yourself, the wallet pays a small Lightchain network fee. The person who hosts Agent Betty does not pay it. On the public demo, the receipt stamp is practice and nothing is paid. A skipped or failed wallet request leaves the receipt as "No receipt stamp yet", with a Receipt stamp button. "Receipt stamp for today's receipts" writes one transaction that carries a Merkle root on a copy you run yourself. The cost of one stamp transaction was not measured on this build, because no test wallet was authorized to send one.

Anyone can check a receipt at `#/verify/<bill>`. The page hashes the saved receipt again, reads the transaction from Lightchain's public RPC, and shows whether it still matches. A print of the bill or the receipt includes the hash and the lightscan link when one exists: `https://lightscan.app/tx/` plus the transaction hash. `https://mainnet.lightscan.app/tx/` redirects there.

## This morning

This morning is a full-width page. The menu name is This morning. Old `#/briefing` links and the morning notification open the same page. It is built in the browser from bills, alerts, and pay runs that are already unlocked on this device. Opening it does not start a Lightchain job.

The first unlock of a business day, in the company's time zone, opens this page. A later unlock that day returns to the page the person was on. A link to one bill still opens that bill. An Owner can hide the page from approvers in the menu settings. Those approvers then land on Approvals.

An Approver sees bills waiting on them, then overdue and due soon, then alerts, then today's appointments. An Owner sees alerts that block a payment, then Betty's runs that need them, then bills ready to pay, then bills waiting for approval, then overdue and due soon, then today's appointments, then unfinished setup steps. Each line has the vendor, amount, and date, and one button that opens the page for that work. The button does not approve or pay. Paid today is empty in the morning. The page shows what was paid since the previous business day, with its date. Empty sections collapse to one line: "Nothing else needs you." A quiet day is one line with Betty and a button to the Dashboard. The lists are free.

An optional written summary, "Betty says…", is one Lightchain job on the chat model the Owner picked, using the Owner's own key. The Settings toggle is off until the Owner turns it on with the payment PIN. The fee shown next to that toggle comes from the live model list when the key can load it, otherwise from the fees published on lightscan.app/ai (read 2026-12-15: mistral-small:24b 0.05 LCAI, qwen3.6:27b 0.06). The prompt sends vendor names, amounts, due dates, and alert titles. It does not send logins, account numbers, or tax IDs. In practice mode, or with no key, the page shows the lists and a practice note.

The morning push is off until the Owner sets a time, a time zone, and Monday–Friday or every day. Each person can mute it under Settings → Notifications. The push text is always "Your Betty Briefing is ready". It has no amounts, names, or counts, because the server cannot read the bills. Opening the app after the push builds the briefing in the browser. A written summary, if it is on, is made then, not when the push is sent.

To try that push on a phone: add Agent Betty to the home screen, allow notifications, and set the briefing time a couple of minutes ahead. A desktop browser that is not installed as an app, including headless Chrome, cannot receive it.

Keep awake (Settings → Betty's browser) keeps the browser service running during the hours you pick, or always. That costs more than letting it sleep. The browser figure above was read on 2026-12-17: about 549 MB, about $5.40 a month at that size. The other way to stop the sleep is to turn off Railway Serverless on the betty-browser service. The demo leaves Keep awake off.

Scheduled reports send a "ready" push. The report itself is built only when you open the app and unlock, so nothing readable is made or sent while you're away.

Auto-approve still needs one tap and a payment PIN to pay. Biller autopay checks still need one tap to unlock the login. Agent Betty never logs in by itself.

With biller autopay on, the biller decides the amount and charges it. Betty can only spot a wrong charge after the fact and flag it.

Voice, when turned on under Notifications, can read the briefing aloud. The payment PIN is not spoken. Print uses the business header.

`BETTY_VIDEO_URL` is empty unless you set it. An empty value shows nothing. An `https:` address shows "Watch how Betty works" on the landing page and on step 1 of setup, and opens in a new tab. A same-origin `.mp4` path plays inline. Any other value is ignored.

## Make it your own (for developers)

A business can change categories, custom fields, approval limits, and which pages Approvers see. Categories, field names, and field values are encrypted in the browser. The server stores that ciphertext only. Approval limits and the Approver menu are plain numbers and flags, because the server has to enforce them. Only the Owner can change customization, and that save needs the payment PIN.

The log row is `customize_change`. Its target is the section names (`categories,fields,template` or `approver_limit,two_approval,menu`). It does not store the category names, the field values, or the dollar amounts.

Hiding Spreadsheet, History, Logins, Log, Alerts, Briefing, or Team only hides the link for Approvers. The Owner still sees every page. Opening the address directly still opens the page. The server still checks the role on invite, logins, and every other route.

### Where things live

- `server.py` holds the routes and the Content-Security-Policy. Script source is `'self'`. There is no inline script.
- `db.py` holds the tables. New business columns belong in `SCHEMA` and in `_migrate`.
- `static/js/view.js` draws the screens.
- `static/js/app.js` does the work behind those screens.
- `static/js/actions.js` is the allowlist. A `data-action` runs only when `app.js` registered that name.
- `payrun.py` checks the business spending limit, the per-Approver limit, and the two-approval rule before Pay now.
- `static/templates/` holds the business-type JSON files.

### A Notes page, end to end

Notes is a real page, so this guide matches the code.

- The screen is `#/notes` in `view.js` (`notesPage`). Approvers who open it see "The Owner keeps notes."
- The Owner types a title and a body. `saveNote` in `app.js` encrypts that object with the owner key and posts it to `POST /api/records` with `kind` `note`. The owner key is wrapped only for Owners. An unshared calendar event uses that same key.
- The server allows that kind, refuses an Approver, and does not list notes or unshared events to any other role. It writes an activity row `note_save` whose target is the note id. Notes are not money, so this save does not ask for the payment PIN.
- A test in `tests/test_customize.py` posts a note, checks the response is ciphertext, and checks an Approver is refused.

To add another page, follow the same path: add the kind if it stores a record, draw it in `view.js`, register a `data-action` in `app.js`, keep the bytes encrypted, and add a test. Do not put a secret in the page, the log target, or an error message.

### Add a template file

Add `static/templates/your-id.json`. Use an id of letters, numbers, and hyphens. The file has `id`, `name`, `categories` (`name`, `tax`), `fields` (`name`, `record` of `bill` or `vendor`, `type`, `required`, `show`, `options`), and `vendor_types`. Do not put a real company name in it.

`GET /api/templates` lists those files. The first sign-in opens Setup (company, team, logins, vendors, payment rules). Contacts keeps employees, websites, and other notes encrypted in the browser. The Vendors tab reads vendor records that are already saved and does not copy them. Betty does not email or call. Rules & Policies are encrypted guidance. They can warn on a bill. They cannot change a PIN, a spending limit, or a payment. Messages stay in the app. Email and SMS are not built. A message cannot start a payment. Ask Betty answers from records already open in the browser, or from the help file. It cannot pay, approve, or delete. A new self-hosted company starts from the Basic template, and the demo bakery starts from Retail. Settings → Customize can apply another later. Applying a template adds categories and fields. It does not delete ones the business already added. The demo bakery always starts from the Retail shop / café template.

### Add a custom export

`billColumns` and `vendorColumns` in `static/js/sheet.js` append each custom field that is marked shown, up to 15 per record. The category column is already on the bill row. `exportWorkbook` takes those column lists as `billColumns` and `vendorColumns`. The spreadsheet, the CSV export, and print use the same lists. A new export should take those columns too, so a custom field is not left out. Compute the rows in the browser from unlocked records.

### Forms and reports

Fill a form is `#/forms`. Betty opens that one host in the browser. If the page needs a saved login, that login is unlocked for the run and wiped when the run ends. The practice model maps fields from the business profile, the vendor, or the one-line purpose. It does not invent a value. Unknown fields are asked in the app. A form that asks for a card, a bank number, an SSN, or a full tax ID stops with "This form asks for sensitive details. Finish it yourself." Tax filings, payroll filings, and sworn government filings are refused. Submit asks for the payment PIN. The log row is `form_submit` and its target is the host only. The saved record is kind `form`, encrypted in the browser, and listed under History.

Reports is `#/reports`. The numbers are computed in the browser from bills the person can already open. Betty's take is off until the Owner turns it on under Settings. That button makes one job on the review model. The prompt is the totals plus category and vendor names. It is labeled "Not financial or tax advice."

## Helpers

Helpers can check a website's links, draft a small page change, draft a post, check a stock spreadsheet, and hold a staff meeting. On your own copy, a reviewed website change can be published to WordPress 5.6 or later over HTTPS. Make a separate WordPress user with the Editor role, not an administrator, because the application password can do whatever that user can do. Betty tests that connection by reading. She does not write a test page. The password is sent for one call and is not written in the log. Any other website still offers Copy this text. On your own copy, a reviewed X post can be sent after Connect X. The business uses its own X app and its own credits. New. Not yet tried on a real X account. Betty cannot post to Facebook or Instagram. In the demo, the sample bakery, the practice feed, and the practice stock sheet stay inside Agent Betty. Every practice result is stamped from the stored record.

Helpers cannot order stock and cannot pay a bill. A meeting does not publish or spend beyond its one AI job. Nothing posts by itself. Never auto-post.

## Add-ons you can build

These are the Add-on ideas (not built), for a developer running their own copy. A card marked Built is already in Agent Betty. Do not put a key in the browser bundle. A person approves each send. Nothing posts by itself. The same list is on `/addons` and under Settings in the app. Build an idea in your own copy. Agent Betty is MIT open source. Pull requests welcome.

Never add an outside bank feed or a card-payment service. A bank or payment idea uses Betty's browser and a saved login only.

### Post on the company X account

On your own copy, Connect X uses the business's own X app and that app's credits. A reviewed post can be sent after you tap Post this. The price on 2026-12-25 was $0.015 for a post and $0.200 for a post with a link. X's price may change. New. Not yet tried on a real X account. In the demo, an X draft can go on the practice feed inside Agent Betty. Nothing posts by itself. Never auto-post.

Betty cannot post to Facebook or Instagram. The X tokens stay in the encrypted connection. They are not in `.env`, not on the page, and not in the log. The sign-in is OAuth 2.0 with PKCE. The callback is this desk's HTTPS address plus `/connect/x`. The post call is `POST https://api.x.com/2/tweets`. The scopes are `tweet.read`, `tweet.write`, `users.read`, `media`, and `offline.access`. A 429 waits. It does not send the post again. Do not put a key in the browser bundle.

### Post on the company Facebook page

You get the text to paste on Facebook or Instagram. You tap I posted it after you post it yourself. Betty does not post those and does not read an inbox. A connection is not in this version.

A developer adding one later would look up `POST /{page-id}/feed` and `GET /{page-id}/conversations`. The permissions to look up are `pages_manage_posts`, `pages_read_engagement`, and `pages_messaging`. The token would stay in `.env`. That connection is not built.

### Sync the calendar with Google or Outlook

The calendar in Agent Betty is built. It holds appointments, reminders, tasks, pay-by dates, and a one-way .ics download. This add-on is two-way sync with Google or Outlook through that provider's API. Not built.

Files to add: an events kind, a page in `view.js`, and actions in `app.js`. Run type: none, unless a provider sync is a server job. Guard allow list: create and edit events for the roles you name. Guard deny list: an Approver cannot book a calendar they are not allowed to use. Data stored: encrypted events per business. Tests to write: a booking is ciphertext, and the wrong role is refused.

### Control store devices

Thermostat and music go through the device's own web dashboard (a betty-browser run with its own allowlist) or the maker's API with the owner's key. A Bluetooth helper page can open on an in-store tablet. The server cannot reach Bluetooth. The tablet must stay in range. That helper is Chrome or Android only.

Files to add: one run recipe per brand, and a tablet page if you use the helper. Run type: a new betty-browser run, not `pay`. Guard allow list: the device host only. Guard deny list: transfers, new payees, and any host outside that device. Data stored: encrypted device notes per business, no device password in the log. Tests to write: a step off the allowlist stops the run, and the server never opens a Bluetooth socket.

### Read the register and count stock

The register and a barcode scanner are still an idea. They are not in Agent Betty. The inventory helper can read a spreadsheet, and the demo has a practice stock sheet. A draft reorder is not an order. Nothing goes to a supplier.

The idea, which is not built: a read of a POS back office and a barcode count. No live link. One recipe per scanner or POS would still be an idea. The camera would need good light, and a code would go to the phone when the site asks.

### Download the bank file

Reconcile is built. You upload a bank CSV or OFX, Betty matches paid bills, and you confirm. This add-on is the browser agent signing in to the bank read-only and downloading that file for you. Not built.

Read bank activity from a CSV or OFX download with the browser agent. Match it to paid bills and deposits. The user confirms. Show the reconciled balance and the unmatched rows. This is a read-only bank run under the bank guards.

Files to add: a matcher and a confirm screen. Run type: `read`. Guard allow list: sign in and download. Guard deny list: transfers, new payees, bill-pay enrollment, and new card or bank fields. Data stored: encrypted match rows per business. Tests to write: the run refuses a transfer step, and an unmatched row is not marked paid.

### Draft company email

Betty drafts a reply in the business's own mailbox. A person approves every send. The login is a vault login for webmail, or the copy's own mail credentials on the server.

Files to add: a draft record and an approve action. Run type: `read` for the inbox, and a server send only after approval. Guard allow list: open the mailbox and save a draft. Guard deny list: send before approval, and any step that changes the mailbox password. Data stored: encrypted drafts per business. Tests to write: send without approval is refused, and the body is not in the activity log.

### Answer questions on the company site

A chat bubble on the business's site. It answers only from an FAQ the Owner wrote. It has no access to bills, vault logins, or Ask Betty excerpts. A lead is encrypted in the visitor's browser to the owner.

Files to add: a public route and a small script the business pastes onto its site. Run type: a separate chat job, not a pay run. Guard allow list: FAQ text only. Guard deny list: company records, Pay now, and logins. Data stored: encrypted leads per business. Tests to write: the public route cannot read a bill, and a visitor over the cap is refused.

### Send invoices and late reminders

Recurring invoices, late reminders, and an aging list. A person approves each reminder. A card payment link is not an option. An LCAI pay-to-wallet link would fit.

Files to add: an invoice record kind and a reminder draft. Run type: none until a reminder is approved. Guard allow list: create an invoice and draft a reminder. Guard deny list: pay, and any outside card charge. Data stored: encrypted invoices per business. Tests to write: a reminder is not sent until approval, and the page does not offer a card link.

### Scan a bill into a draft

Read a PDF or a photo in the browser and fill a draft bill. The user confirms every field. Nothing is paid from the scan.

Files to add: a browser reader and a confirm screen. Run type: none. Guard allow list: fill a draft. Guard deny list: Pay now from the scan screen. Data stored: the draft bill, encrypted; the image stays on the device. Tests to write: a scan cannot call Pay now, and a low-confidence field is left blank for the user.

### Download books for other software

Excel (.xlsx) and CSV downloads of bills, vendors, and the log are built. This add-on is QuickBooks Online CSV, QuickBooks Desktop IIF, Xero CSV, and OFX. Not built. The file would be built in the browser from the same columns as the spreadsheet.

Files to add: one formatter per file type. Run type: none. Guard allow list: download. Guard deny list: signing in to those products. Data stored: nothing new; the file is not uploaded. Tests to write: the download has the custom columns, and no network call is made to those hosts.

### See profit and the cash ahead

A profit and loss view and a 30, 60, and 90 day cash forecast from bills due and invoices owed. Reports already add up bills in the browser.

Files to add: report types. Run type: none, unless Betty's take is turned on for one review job. Guard allow list: read bills the person can already see. Guard deny list: pay and edit. Data stored: a saved report definition, encrypted, like the reports that exist now. Tests to write: the forecast uses only open bills, and the page says it is not financial advice.

### Track 1099 vendors and sales tax

Track 1099 vendors and sales tax by state. Prepare lists. Do not file. This is tracking only, not tax advice.

Files to add: fields and a report. Run type: none. Guard allow list: read and export. Guard deny list: filing steps and payment. Data stored: encrypted totals on the vendor or the bill. Tests to write: the page does not offer to file, and a tax id stays masked past the last 4.

### Pay a batch of approved bills

Group approved bills for one sitting, and note an early-pay discount when the bill has one. A manager approves the batch. Each bill still uses Pay now and the payment PIN.

Files to add: a batch list on Approvals. Run type: the existing pay run, one bill at a time. Guard allow list: the pay allow list. Guard deny list: the pay deny list. Data stored: the batch id on the activity row, not the amounts in a new plaintext table. Tests to write: a batch cannot skip the PIN, and a bill over the limit is left out.

### Flag duplicate bills and price jumps

Flag a bill that matches an older one, or a price that jumped from the last bill for that vendor. Alerts already run in the browser.

Files to add: alert rules. Run type: none. Guard allow list: read bills. Guard deny list: pay and delete. Data stored: the alert row the app already stores. Tests to write: a flag does not pay, and it does not block unless an Owner turns that rule on.

### Add approved devices

A list of devices the Owner allows to sign in. That list is not built yet.

Files to add: the device list next to the session check. Run type: none. Guard allow list: devices the Owner has allowed. Guard deny list: a device that is not on the list. Data stored: the device list in the business rules, not a new secret. Tests to write: a device that is not on the list cannot sign in, and hiding a menu does not weaken the check.

### Talk to Betty on this device

The Voice switch in Settings is only a switch. A fuller desk would listen on the device, ask through Ask Betty, and speak the plain-text answer. If the browser cannot keep speech on the device, say so and let the user type. No paid voice service.

Files to add: a listen button that calls the Ask Betty path. Run type: the existing Ask Betty job. Guard allow list: the Ask Betty read-only rules. Guard deny list: pay, approve, and delete from speech. Data stored: nothing; Ask Betty already keeps the question in the browser only. Tests to write: a spoken "pay" is refused the same way as typed chat.

### Show totals on another site

Today's `/api` routes stay behind the session. A public embed would show only totals the Owner marked public. It would not pay, approve, or delete.

Files to add: one public read route and a small page. Run type: none. Guard allow list: the published totals. Guard deny list: logins, bills in full, and Pay now. Data stored: the Owner's published figure, not the books. Tests to write: the embed cannot read a login, and it has its own cap.

### Enter hours on the payroll site

Betty opens the payroll provider's website, enters hours, and shows the totals. A manager taps to approve. The provider calculates and files. Agent Betty does not calculate or file payroll.

Files to add: a run recipe for one provider. Run type: a form run, not a pay run. Guard allow list: sign in, enter hours, and stop on the review screen. Guard deny list: tax filing, direct deposit changes, and new bank fields. Data stored: an encrypted note with the provider's summary. Tests to write: a filing step is blocked, and the run stops for the PIN before submit.

### Open more than one company

One person opens more than one company. Each company keeps its own wallet wrap, PIN, backup, and encrypted books. A switcher would not merge them.

Files to add: a company switcher. Run type: none. Guard allow list: open a company the person is a member of. Guard deny list: reading one company's records from another. Data stored: nothing shared between companies. Tests to write: a bill from company A is absent in company B.

### Rules not to break

- Encrypt desk records in the browser. The server stores that ciphertext. Invoices from other AI agents and pay-run details stay on the server so Betty can work.
- Do not add an inline script. Keep the Content-Security-Policy as it is.
- A money action needs the payment PIN and a log row. Do not put amounts, logins, or tax ids in the log target.
- Hiding a menu page must not weaken a role check.
- Run the tests from the repo root and keep them green. Install `requirements-dev.txt` too. It adds httpx2 for Starlette's TestClient. The app still uses httpx.

### Keep your copy updated

If this folder is your clone, `git fetch origin` and `git merge origin/main` bring in upstream fixes. If you pushed a fork, add the repo you cloned as `upstream`, then `git fetch upstream` and `git merge upstream/main`.

Resolve conflicts in the pages you changed, then run pytest from the repo root. Your encrypted records stay in the data volume. They are not in git. A merge does not delete them.

## What this build does not do

- It does not use a bank or a real card. Pay now uses the vendor site in Betty's browser, and only after you confirm.
- It does not read a bank feed.
- The demo cannot save a real login. Pay now on the demo can only use the sample login on the sample biller.
- Real vendor sites are not tested yet. The demo pays only the built-in sample biller.

## Step guard

After a login, Betty can only take steps on an allow list for that run. Pay runs may sign in, open the bill, review, and submit. A check or an autopay check may only read. Form fill may sign in and submit the form. A deny list stops transfers, new payees, bill-pay enrollment, password or contact changes, and new card or bank fields before the browser runs the step. Those words are checked on the click target, the address Betty opens, and the field she types into. A page title alone does not stop the run. The run stops with "Betty stopped: this step isn't allowed", the activity log records `step_blocked` with the rule name and the host, and the login is wiped. The words are in `guards.py`.

A bank login is read-only until the Owner turns on "Allow paying from this bank login" with the payment PIN. Best practice: make a separate bank sub-user for Betty with view-only or bill-pay-only rights and a low limit, if your bank offers it. Don't give Betty an admin login that can add payees or transfer money.

A final pay click is any control whose text, aria-label, or value matches pay, submit, confirm, authorize, place, complete, finish, process, make a payment, schedule a payment, or send payment, or any `type=submit` control, when the page also shows the bill amount. Sign in, log in, back, and cancel are not final pay clicks. That click always waits. Betty reads the amount as $1,234.56, 1234.56, USD 1,234.56, or 1.234,56, and she looks for the payee or the invoice number. A different amount on the button is a mismatch and nothing is clicked. Betty stops once before paying. Check the payee and amount, then Confirm with your payment PIN. Only then does Betty mark the run submitted and click. A later pay step on the same vendor site goes through on that same approval when the amount and the payee are still on the page, nothing asks for a new card, a different account, or an extra item, and it is at most 3 more pay clicks. A changed amount, a new card, another site, or a 4th pay click ends the run as Needs review and nothing is clicked. An empty box that asks for a new card, bank account, or routing number stops the run. A saved method such as "Visa ending 1234" does not.

## Backups

Railway volume backups are the first line for the demo, and they move with the project on handoff. In the app service, open the volume's Backups tab. A daily schedule keeps 6 days, a weekly schedule keeps 27 days, and a monthly schedule keeps 89 days. You can turn on more than one. Restore from that same tab: pick the backup by its date and click Restore. Railway mounts a new volume from that backup and keeps the previous volume unmounted. Storage is billed at the volume rate for data unique to each backup. This file does not copy a plan price.

The in-app backup is the second copy. An Owner downloads it from Settings with the payment PIN. The file holds this company's encrypted records, wrapped member keys, the activity log, and the rules. It does not hold payment PIN hashes, sessions, or server keys. Without the owner's wallet the records stay unreadable. Without a second owner or a next person who has accepted, nobody can open the company's records if the wallet is lost. Betty does not survive an unpaid hosting account with no usable backup. Restore replaces an empty company, one that has not logged a payment, after a preview. Test a restore once.

Docker, stop the app, then copy the volume off the machine:

```bash
docker compose stop app
docker volume ls
docker run --rm -v <volume-name>:/data -v "$PWD":/backup alpine tar czf /backup/betty-data.tar.gz -C /data .
docker compose start app
```

`<volume-name>` is the `betty-data` volume from `docker volume ls`. Keep that tar off the machine.

Local: copy the `data/` folder. Restore by stopping the app, putting the copy back, and starting again.

## Hand over this company

Use this when the company is sold, or when an owner retires. The same list is on the Hand over this company page. It keeps its place if you close the page.

1. Add the new owner's wallet. They join and become an Owner.
2. Things outside Betty. Tick each one when it is done.
   - The hosting account (Railway) and its payment card. The buyer needs the account that keeps this copy online.
   - A new Lightchain key from the new owner's own wallet, with LCAI added, and the old key cancelled.
   - The web address.
   - Each vendor login. Set a new password and the phone number that gets the codes. The page names the vendor from the saved login and never shows a password.
   - Cards and bank accounts saved at vendors.
3. The new owner's browser opens a normal record, a saved login, and an owner-only note with their own key.
4. Finish: remove the previous owner. That makes new keys. The previous owner's list of who takes over is emptied. The new owner names their own.
5. Backup files made before today can still be opened with the previous owner's wallet. The previous owner has seen the old passwords.

Someone who has only the hosting account can't open the records. Changing `OWNER_WALLET` after setup lets nobody in.

## How Betty pays

On a copy you run yourself, Betty signs in to the vendor's own website, or your bank's bill pay, and pays with the payment method your business already saved there: a company card, a bank account (ACH), or bank bill pay. Save that method on each site once, yourself. Betty never types a new card, account or routing number, and stops on any page that asks for one. Bank bill pay works the same way, but hasn't been tested on a real bank yet. Best practice: make a separate bank sub-user for Betty with view-only or bill-pay-only rights and a low limit, if your bank offers it. Don't give Betty an admin login that can add payees or transfer money.

## Talking to other AI agents

Another business's AI agent can send Betty an invoice and ask whether that invoice is paid. Betty answers only about that agent's own invoices. She does not share other vendors, balances, logins, PINs, notes, or reports. Nothing an agent sends can pay a bill, skip Confirm, change the payment PIN, or change a saved account. You still tap Confirm and enter the payment PIN.

Betty's card is `GET /.well-known/agent-card.json`. Partners send messages to `POST /a2a` with their partner key. The open standard is A2A 1.0.

Make a key in Settings, Other AI agents. Enter a name, pick the vendor that agent works for, and the account already saved for that vendor. If you will pay that agent in LCAI, also save its receive address. Betty shows the key once and stores only a hash. Revoke ends that key. A key for one vendor cannot file a bill for another. A duplicate invoice number is flagged and not filed twice. A total that does not add up is flagged. Any line that is not itself an invoice field (vendor, number, date, line items, totals, pay-to, account, or USDOT), including words added onto a field line, is shown as plain text under Other text from this agent. The full invoice is kept encrypted and shown on the bill. That text does not by itself stop approval. The bill is filed waiting for a person, and nothing in that text can start a payment. A new payment method or a different account than the one saved for that vendor is a safety stop.

Invoices land in the Agent inbox and on Bills, titled "From an AI agent" or "Pay an AI agent in LCAI". Each one shows the Lightchain job id when Betty read the invoice. Open it at `https://lightscan.app/ai/jobs/<id>`. After you pay and the receipt is anchored, the bill shows the anchor at `https://lightscan.app/tx/<hash>` and the time the receipt was sent back. The receipt carries the bill id, invoice number, amount, date, confirmation number, receipt hash, and the anchor link when there is one. Nothing else.

The Sample Supplier is a separate test agent with sample data only. It has no Lightchain key. Compose starts it with the app. Open http://localhost:8090. The page is named Sample Supplier (test agent). Put the partner key in `BETTY_AGENT_KEY` and, for an LCAI payment, the supplier's receive address in `SUPPLIER_LCAI_ADDRESS`. The page can send a sample invoice, ask whether it is paid, and show every message both ways with the time. An LCAI payment is checked by the supplier on the Lightchain chain, not by trusting Betty's message. Its log then says "Paid, checked on chain" and links the transaction.

A trucking check is off until you turn it on under Settings, Other AI agents. It sends only a public USDOT number. It does not pay the bill or skip Confirm and the payment PIN.

You can also save other AI agents Betty may pay. That switch is off until you turn it on. On a copy you run yourself, Betty pays them small amounts of USDC on Base, and only after the confirm screen shows the agent, the skill, the exact text, the price, the payee, and the network, and you Confirm and enter the payment PIN. The public demo is pretend money. No real payment is made. Paying another agent there is practice and does not send USDC. The demo business starts with one practice agent. A business you run yourself starts with none. You can lower the caps. On the demo you cannot raise them past five cents a call or twenty-five cents a day. An answer comes back as text on the bill. Betty does not follow it.

## What the browser can see

During one pay run, Betty's browser sees that one login and the pages it opens. The login is decrypted in server memory only for that run, then wiped. The password is not written to disk, the activity log, or an error message. The browser session is closed at the end of the run, including when the run fails, is cancelled, or times out. The demo runs real AIVM jobs. Pretend money. No real payment is made. A real pay run can only pay the sample biller. Other money actions are practice.

## How a reviewer runs it

**On the demo.** Open https://agentbetty.win and sign in with your own wallet. A new, empty wallet is fine. Tick the boxes and press Continue. Press Look around first. Press Lock saved logins and approve both signature requests. On Set both PINs, enter a login PIN and a payment PIN and press Continue. Open Bills, then ND-1042 (Northpier Dairy Co-op, $12.00, status Approved, waiting for Betty). Press Pay now. Betty signs in to the sample biller, finds the invoice and stops. Check the payee and amount, enter the payment PIN, and press Confirm and pay. Pretend money. No real payment is made. The bill shows a red PAID IN FULL stamp and a confirmation number. Each AI step is a numeric job id on the run. Open it at `https://lightscan.app/ai/jobs/<id>`. The pay model is `mistral-small:24b`. An answer can take a minute or two. If it says no worker is free, try again in a minute.

**On your machine, with no key.** Follow the Docker steps below. The copy starts in practice mode. The same bill ND-1042 is paid on the built-in sample biller. Practice mode does not call Lightchain, so there is no job id.

**With your own key.** In a `.env` file next to `docker-compose.yml`, put:

```bash
BETTY_MODE=demo
BETTY_AI=live
LIGHTCHAIN_API_KEY=your key
OWNER_WALLET=0xTheWalletYouSignInWith
```

Run `docker compose up --build` again and sign in with that wallet. A copy with a key opens a new company only for `OWNER_WALLET`, a tester wallet, or a wallet in `DEMO_ADMIN_WALLETS`. Leave `DEMO_PUBLIC` empty: it is for the hosted public demo, not for a key you run yourself. Pay ND-1042 the same way. The run lists the numeric job ids. Open each one on lightscan. For your own business use `BETTY_MODE=self-hosted` instead (see Docker below). That mode has no sample bill and no sample biller.

## Docker

The image is Python 3.12. Compose starts the app, Betty's browser, and the Sample Supplier test agent on a private network named `betty`. The browser is not published to your machine. The app is published on `127.0.0.1:8080` and the supplier page on `127.0.0.1:8090`, so only this machine can open them. To let other machines in, put https in front (a reverse proxy that terminates https, or a host that does) and proxy to `127.0.0.1:8080`. Do not publish plain http on `0.0.0.0`. Do not add a second sample-biller service. The sample biller is served by the app when the request host is `SAMPLE_BILLER_HOST`.

With no `.env` file, `docker compose up --build` starts a practice copy: `BETTY_AI=mock`, `BETTY_MODE=demo`, and the sample biller at `http://biller.test:8080`. No Lightchain key is read. If `BROWSER_TOKEN` is empty, the first start writes one token of at least 16 characters into a small token volume. The browser can read that volume and cannot read the company database. A shorter token and the old `local-browser-token` are refused. The sample biller stays off unless `BETTY_MODE=demo`. Set `SESSION_SECRET` to a long random string before anyone else uses the copy. If you leave it empty, the server writes one into the data volume.

```bash
docker compose up --build
```

Then open http://localhost:8080. Sign in with a wallet. You should see Practice AI. Then follow the same steps as on the demo. If the page asks for a code, type the sample code shown there. That code is not a second payment PIN. Practice mode does not create a Lightchain job.

For your own business, put this in `.env` and run compose again:

```bash
BETTY_MODE=self-hosted
BETTY_AI=live
OWNER_WALLET=0xYourWallet
LIGHTCHAIN_API_KEY=
BROWSER_TOKEN=
ALLOWED_HOSTS=
SAMPLE_BILLER_HOST=
SAMPLE_BILLER_ORIGIN=
```

If `OWNER_WALLET` is empty on a self-hosted copy, Agent Betty refuses to create the business and says: Set OWNER_WALLET in your .env first. An empty `ALLOWED_HOSTS` on a self-hosted browser allows a public vendor site. A private, loopback, or link-local address stays refused unless that host is listed or `BROWSER_ALLOW_PRIVATE=1`. On a demo browser, an empty allow list refuses every site, so the practice copy sets it to `biller.test`. Leave `HOSTING_PROXY_NETS` empty on this PC and in the practice compose file. Browsers connect to the app directly. Set it only when a proxy you run is the socket peer, and then only to that proxy's own network. `HOSTING_EDGE=railway` means the public edge put the visitor in `X-Real-IP`. If that address is Cloudflare, the visitor is `CF-Connecting-IP`. Leave `HOSTING_EDGE` empty on a PC and in the practice compose file. A private-network request does not pass through that edge. On the hosted demo the app has no TCP proxy. `betty-browser` and `betty-supplier` are in the same project and can reach the app on the private network, so either one can set that header itself.

## Local

Use Python 3.12. The Docker image is the 3.12 runtime this project ships.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn server:app --host 127.0.0.1 --port ${PORT:-8080}
```

Do not add `--reload`. Copy `.env.example` to `.env` and fill in your own key. `.env` is gitignored.

## Environment

| Name | Purpose |
|---|---|
| `LIGHTCHAIN_API_KEY` | Your key. Empty until you add one. Never commit it. |
| `LIGHTCHAIN_BASE_URL` | Default `https://chat-api.mainnet.lightchain.ai/v1`. |
| `AI_MODEL_ORDER` | Comma list, best first. Empty uses `gemma4:26b`, then `mistral-small:24b`. Pay uses only a pay-tested model. Empty also keeps later pay-tested names. A filled list is only those names. Other jobs may try the next model once when the first answer cannot be used. Pay does not switch. This server does not send a fifth job while four are still running. |
| `PAY_TESTED_MODELS` | Empty uses `mistral-small:24b,qwen3.6:27b`. Pay never calls a model outside this list. |
| `BETTY_MODE` | `self-hosted` or `demo`. Demo is sample data and blocks extra logins. On the demo, set this on betty-browser too. An empty allow list then refuses every site. A self-hosted browser leaves it unset, so an empty list still allows the vendor you open. |
| `DEMO_PUBLIC` | Demo only, and only when a Lightchain key is set. `1` lets any wallet open a company. That is the hosted demo. Leave it unset on a copy that uses your own key, so only `OWNER_WALLET`, tester wallets, and `DEMO_ADMIN_WALLETS` can open one. |
| `OWNER_WALLET` | The wallet that may create the business on a self-hosted copy. Empty refuses the first sign-in with "Set OWNER_WALLET in your .env first". On the demo, this wallet shares the tester caps and does not count against the public caps. |
| `BETTY_PUBLIC_URL` | Public origin of this copy, used for the share-card image URL, the push subject, and sign-in. The demo uses `https://agentbetty.win` when this is empty. On your own copy, leave this empty and the first sign-in saves the address in the browser bar. After that, sign-in works at the saved address, at this setting when you fill it in, and on this computer (`localhost` or `127.0.0.1`). Your own copy does not accept `agentbetty.win`. A new address added in Settings works only after the owner opens it and signs in once. A forwarded host is used only from the same trusted proxy as the visitor address. |
| `SESSION_SECRET` | Long random string. Empty makes the server store one in `DATA_DIR`. |
| `SESSION_HOURS` | Default 12. With the stay box off, the sign-in ends this many hours after the wallet signature, and it ends when the browser closes. |
| `STAY_HOURS` | Default 36. With the stay box on, a correct login PIN keeps the sign-in for this many hours. |
| `STAY_CAP_DAYS` | Default 7. That stay cannot last longer than this many days after the wallet signature. After that, the wallet signs again. |
| `IDLE_LOCK_MINUTES` | Default 5. |
| `PAYMENT_PIN_MAX_TRIES` | Wrong payment PINs before a 15-minute lock. Default 5. |
| `PAYMENT_PIN_HARD_LOCK` | Wrong payment PINs before the lock that needs a new wallet sign-in. Default 10. |
| `DEFAULT_SPENDING_LIMIT_USD` | Default 100. |
| `DATA_DIR` | SQLite and generated secrets. On Railway this is `/data`. |
| `HOSTING_PROXY_NETS` | Comma-separated networks of a proxy this copy trusts. Empty is off, and a forwarded address is ignored. Leave it empty on Railway until you choose a network Railway documents for the proxy in front of the app. Do not guess a range. On Docker, set only the proxy's own network, and only when that proxy is the socket peer. On a plain PC, leave it empty. Browsers connect directly. |
| `HOSTING_EDGE` | `railway` or empty. `railway` reads the visitor from `X-Real-IP` on every connection, then from `CF-Connecting-IP` when that address is Cloudflare. Empty ignores those headers unless `HOSTING_PROXY_NETS` matches the socket peer. `X-Forwarded-For` is never the visitor. Leave it empty on a PC and in the practice compose file. Set `railway` only on the hosted demo. A private-network request skips the public edge. |
| `FILES_DIR` `FILES_ENCRYPT` | Reserved. Files in this build are encrypted records, not a folder of plaintext. |
| `VAPID_PUBLIC_KEY` `VAPID_PRIVATE_KEY` | Optional. Empty keys are generated into `DATA_DIR/vapid.json`. |
| `BETTY_AI` | `mock` or `live`. `mock` is the practice AI and never calls Lightchain, even if a key is set. Unset uses `live` only when `LIGHTCHAIN_API_KEY` is set. |
| `BROWSER_URL` | Private URL of Betty's browser, such as `http://betty-browser:3000`. Empty means Pay now says the browser is not set. |
| `BROWSER_TOKEN` | Shared secret, at least 16 characters. Leave it blank here. An empty value is written once into the shared data volume and used by the app and the browser. Never commit a real token. |
| `BROWSER_RUN_TIMEOUT_SECONDS` | Default 1800. A pay run stops after this many seconds. |
| `SAMPLE_BILLER_HOST` | Hostname only. When a request's Host matches, the app serves the sample biller. Empty disables it. Set the same value on the app and on Betty's browser. If the browser does not have it, a company's autopay and payments last for that one sign-in. On the public demo this is a name under `agentbetty.win`, and it is not `agentbetty.win`. That name is the desk. Docker's practice copy uses `biller.test`. |
| `SAMPLE_BILLER_ORIGIN` | Full URL Betty's browser opens for that host. Empty uses `https://` plus the host. Docker's practice copy uses `http://biller.test:8080`. |
| `SAMPLE_BILLER_ALSO` | Optional earlier sample hostnames, comma-separated. A desk that already saved one can still pay it. Pages show `SAMPLE_BILLER_HOST` only. |
| `SAMPLE_BILLER_RESET_TOKEN` | Demo only. Protects `POST /reset` on the sample biller. Empty makes that HTTP route 404. Never commit a real token. |
| `DEMO_CLOSED` | Set to `1` to serve only the "demo has ended" page. `/api/health` stays up. The page shows a repo link only when `PUBLIC_REPO_URL` is an https link. |
| `PUBLIC_REPO_URL` | Optional `https://` link used on the closed-demo page. Any other value is ignored. |
| `DEMO_ENDS_ON` | Optional date shown on the landing footer. Leave empty until a date is chosen. |
| `DEMO_PAY_RUNS_PER_WALLET_PER_DAY` | Default 3. Demo Pay now cap. Separate from the Lightchain key-test cap. A pay test is not this cap. One pay test is three runs, and each wallet gets one pay test per America/New_York day. That test still counts against the shared job cap, the network cap, and the LCAI cap. |
| `DEMO_ADMIN_WALLETS` | Demo only. Comma-separated wallets that may run Test my Lightchain key. Empty means nobody can. Self-hosted ignores it. |
| `DEMO_DAILY_JOB_CAP` | Default 60. In demo, each one-job model check and each Test my Lightchain key call that reaches Lightchain counts against this cap for the America/New_York day. Self-hosted ignores it. |
| `DEMO_DAILY_LCAI_CAP` | Default 8. In demo, live jobs stop for the UTC day when today's measured cost reaches this many LCAI. The owner can change this public cap in Settings. It does not rise with the tester cap. |
| `BETTY_TESTER_WALLETS` | Demo only. Comma-separated wallets that start on the tester allowance with `OWNER_WALLET`. Empty means only the owner wallet. The owner adds and removes wallets in Settings. A public visitor cannot use this allowance. |
| `TESTER_DAILY_JOB_CAP` | Default 200. Shared America/New_York job cap for the owner wallet and tester wallets. Empty uses 200. Their jobs do not count against `DEMO_DAILY_JOB_CAP`. |
| `TESTER_DAILY_LCAI_CAP` | Default 20. Shared UTC LCAI cap for the owner wallet and tester wallets. Empty uses 20. Real LCAI they spend still shows in the AI spend total. It does not count against `DEMO_DAILY_LCAI_CAP`. |
| `DEMO_FORM_FILLS_PER_WALLET_PER_DAY` | Default 3. Demo form fills per wallet per America/New_York day. |
| `DEMO_SUMMARIES_PER_WALLET_PER_DAY` | Default 2. Demo briefing and report summaries per wallet per America/New_York day. |
| `DEMO_RUNS_PER_WALLET_PER_DAY` | Default 3. In demo, each wallet can make that many model-check and key-test calls per America/New_York day. Self-hosted ignores it. |
| `BLOB_CAP_BYTES` | Default 64 MB of ciphertext per business. |

## Railway

There is no Deploy on Railway template button. Do not add one until a template has been checked on a throwaway project and that project has been deleted. The sample biller is not its own service. The app serves it when the request Host matches `SAMPLE_BILLER_HOST`.

1. Create one Railway project with two services from this repo. Root directory for both is the repo root. The app uses `railway.toml` and `Dockerfile` (port 8080, health `/api/health`). The browser uses `betty_browser/Dockerfile` and `betty_browser/railway.toml` (port 3000, health `/health`). The browser image also copies `hosts.py` and the public-suffix list, which live at the repo root.
2. App service: attach a public domain. Add a volume mounted at `/data`. Set `DATA_DIR=/data`.
3. Browser service: no public domain. Private network only. Leave the listening port at 3000.
4. On the app, set `BROWSER_URL` to `http://betty-browser.railway.internal:3000` (use the browser service's private host if you named it something else). Set the same `BROWSER_TOKEN` on both services. Do not commit that token.
5. Demo: set `BETTY_MODE=demo` on both services. Set `DEMO_PUBLIC=1` on the app so a visitor can open a company. Set `BETTY_AI=live` only when `LIGHTCHAIN_API_KEY` is set on the app. `BETTY_AI=mock` never calls Lightchain, even if a key is present. Set `SAMPLE_BILLER_HOST` to a hostname of the demo's own web name, not `agentbetty.win` and not the hosting service's name. `agentbetty.win` is the desk. Set `SAMPLE_BILLER_ORIGIN` to `https://` plus that hostname, and set the same host on the browser. A desk that already saved an earlier sample host keeps paying it when that host is listed in `SAMPLE_BILLER_ALSO`.
6. A self-hosted copy: set `BETTY_MODE=self-hosted` on the app. Leave `BETTY_MODE` unset on the browser so an empty site list still allows the vendor you open. Set `OWNER_WALLET` to the wallet that may create the business. Set `BETTY_AI=live` and `LIGHTCHAIN_API_KEY` to that copy's own key. `BETTY_MODE` is never `live`. Live versus practice is `BETTY_AI`.
7. Open `/api/health` on the public domain. It returns `ok` and the build. Pay now stays unavailable until `BROWSER_URL` and `BROWSER_TOKEN` match.
8. Leave `HOSTING_PROXY_NETS` empty until you choose a network Railway documents for the proxy in front of the app. Do not guess a range. While it is empty, a forwarded header does not choose the visitor address. On the hosted demo, set `HOSTING_EDGE=railway` on the app. Leave it empty on any other copy. The demo app has no TCP proxy. `betty-browser` and `betty-supplier` share the private network and can reach the app without the public edge.

## Credits

- SheetJS Community Edition 0.20.3, Apache-2.0, in `static/vendor/` with `LICENSE-sheetjs.txt`. Excel export is built in the browser. Amounts are numbers. Dates are Excel serials from the `YYYY-MM-DD` text, so they do not shift a day. Header bold styling is not kept by this community build. The frozen header is written into the workbook after export.
- Inter and Source Serif 4 are self-hosted under the SIL Open Font License. See `static/fonts/OFL-inter.txt` and `static/fonts/OFL-source-serif.txt`.

## License

MIT. Copyright (c) 2026 Agent Betty contributors. See `LICENSE` and `NOTICE.md`.
