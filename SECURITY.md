# Security

Bills, vendors, logins, receipts, notes, history, and bill alerts are encrypted in the browser with the business data key before upload. Those saved copies are ciphertext. Invoices from other AI agents and pay-run details are kept on the server so Betty can work. Those rows are plain text. Some actions send more plaintext to this server, and Ask sends a copy to the AI service. The list is in "What the server can see".

## Keys

- The member key comes from a wallet signature of a sentence that names this site's host, the wallet, and a random salt stored for that member. HKDF-SHA256 turns that signature into an AES-256-GCM key. It stays in browser memory. A signature of a different host, or of the older sentence that named only the wallet, does not open the vault. An existing vault moves on the next sign-in: the older sentence opens the saved key once, then the key is wrapped for this site.
- The login PIN and a per-device secret wrap that key. PBKDF2-SHA256 (600,000 iterations) stretches the PIN. The secret stays on the server and is mixed in with HKDF, so a copy of this browser cannot try the PIN offline. The server gives the secret out only after it counts that device's attempt, and it stops after five wrong tries until the next wallet sign-in. The failure count is stored in the IndexedDB wrap, and the fifth wrong try deletes that wrap in every tab. Logging off does not clear that lock. Only the next wallet sign-in does. Remove this computer deletes that device's record. Each person on a shared computer has their own saved setup.
- Each member has an ECDH P-256 key pair. The public key is stored in plaintext. The private key is encrypted with the member key.
- The Owner's browser makes the business data key and wraps it to each member. Removing a member re-encrypts every record under a new key and drops the removed wrap.
- The payment PIN is an argon2id hash on the server. It is required to approve, to change the spending limit or the pay model, to turn receipt anchoring on or off, to add or edit a login, to mark a Needs review bill paid by hand, to turn an alert rule off, to change a rule threshold, and to clear a Critical security alert. Five wrong tries lock payments for 15 minutes. Ten wrong tries lock them until a fresh wallet sign-in and a new payment PIN.

## What the server can see

Ids, member wallet addresses, roles, public keys, wrapped keys, timestamps, the spending limit, PIN hashes, lockout counters, and the activity log's time, wallet, action code, and target id. Activity detail blobs are ciphertext. Bill terms stored on the server are: business_id, bill_id, rev, amount_cents, terms_digest, vendor_id, due_date. The due date is kept for the duplicate-bill window and the auto-approve reminder. The terms digest is an HMAC under a key derived from the business vault key. It covers the payee, the invoice key, the pay-site host, and an account fingerprint. The server cannot read those four back. An approval promise stores the amount and that digest. A pay run holds the payee and the invoice in memory so Betty can type them, and does not write them into a table. Other plaintext the server keeps: ids, wallet addresses, roles, public keys, wrapped keys, timestamps, spending limits, PIN hashes, lockout counters, activity action codes and target ids, vendor pay fingerprints, and invoices another agent sent (invoice number, amount, pay-to, and status). Security alerts are short fixed sentences and do not include vendor names or amounts. Push text for bills is only "Agent Betty: you have bills to check."

These actions send plaintext, and only for that action:

- A server-mode pay run, a check, and an autopay run send that vendor's username and password. The server holds them in memory for the run and wipes them when the run ends.
- Filling a form sends the login for that form, for the run only.
- Saving a vendor sends that vendor's pay site.
- Approving a bill sends the amount and the terms digest.
- Ask sends the question and the matching bills, contacts, and sheet rows to the AI service. Your question and the matching bills, contacts and sheet rows are sent to the AI service. When a question matches a paper you can open, those matching lines are sent too, with the paper name and the page. Taxes, new hire papers, accident reports, and unemployment claims are left out until the owner turns that drawer on. The answer is returned once and then cleared. The server does not keep the answer text. It keeps the job status, the job id, and the cost.
- The first rows of an office sheet are sent so Betty can label the columns. A long digit run in a column that is not a quantity or a price is masked first.
- An invoice from another agent arrives as the text that agent sent.

## What the server cannot see

The stored bill, vendor, login, receipt, note, and bill-alert records stay ciphertext. An invoice from another AI agent is not one of those records. The server does not keep Ask answers, and it does not store office workbook files. Without a second owner or a next person who has accepted, nobody can open the company's records if the wallet is lost. Nobody else gets the recovery phrase or the PINs.

## Session and backups

Set a long random `SESSION_SECRET` before you share a copy. If it is empty, the server writes one into `DATA_DIR/session.secret` (mode 600) and does not commit it. Back up the data volume. The backup is ciphertext plus the wrapped keys. It is readable only by the members' wallets. Sign-in and an invite reply use an EIP-4361 message for a Betty host. The nonce works once, and the message expires after 10 minutes. The page shows that same message before the wallet asks for a signature.

## The Lightchain key

The server holds only `LIGHTCHAIN_API_KEY`. It does not hold a wallet or a seed. Rotate the key by replacing that variable and restarting, then revoke the old key on Lightchain. Pay runs call the model only when `BETTY_AI=live`. On the demo, `BETTY_AI=live` runs real AIVM jobs inside a daily budget. Pretend money. No real payment is made. A real pay run can only pay the sample biller. Other money actions are practice. `BETTY_AI=mock` stays on practice AI and does not call Lightchain, even if a key is present. Test my Lightchain key is still the only other call, and in demo mode only a wallet listed in `DEMO_ADMIN_WALLETS` can run it. With no key, that button makes no network call, counts nothing, and says the key is not set.

## Receipt anchors

Only a salted hash of a receipt goes on Lightchain. The salt and the receipt JSON stay inside the encrypted receipt. Nothing about the business (amounts, vendor names, hosts, confirmation numbers) is readable from the chain data. The server's `anchors` table stores the bill id and the transaction hash so another device can show the link. It does not store amounts or names. Turning anchoring on or off needs the Owner's payment PIN and writes `anchor_change` with the target `on` or `off` only.

## Pay now

The amount and the spending-limit check use the amount the signed-in person's browser decrypted. The human confirm screen, plus the payment PIN, is the final check on the amount. Pay now also requires a `bill_approve` row in the activity log for that bill, written after the latest edit, and the bill's current rev has to match the rev stored on that approval.

Betty's browser is a separate service on the private network. Every call needs `BROWSER_TOKEN`. During a run it can see the one login and the pages on that vendor's site. It keeps nothing afterwards: the session is closed and the login is deleted from memory on success, failure, cancel, or timeout. Passwords are masked in the page outline. A real pay run in the demo can only pay the sample biller with the sample login. Other money actions in the demo are practice and make no real payment. A real login is not sent to the browser in demo mode. The browser URL and token are not in `/api/config`.

## Activity log

The log is append-only in the app. Each row is hashed to the one before it. That catches an edited or deleted row. Someone with full write access to the database could rebuild the whole chain. An exported log is a copy outside the server. A member cannot write bill_paid or bill_mark_hand. The server writes those. A business profile save records the field names only. The values stay in the encrypted profile.

## Request limits

Request counts use one in-memory bucket per key for this process. If Betty ever runs as more than one process, that storage has to be shared, or each process would keep its own count. The numbers live in one table in the limit helper. A refusal is HTTP 429 with a plain sentence and Retry-After. Demo daily caps are a separate rule and still stop a free wallet from using up the day.

## Bill and pay states

A pay-run move goes through the state machine in `machines.py`. A move that is not in that machine is refused. A paid run may be marked needs review by a later check on that same run, and it does not go back to running. Cancelled, expired, timed out, and failed stay put unless a click was sent. That click moves the run to interrupted.

A company's own bill keeps its label inside the encrypted record. The server does not read that label. The browser does. Before the server records an approval it checks that the person is an owner or an approver who holds the vault key, that the payment PIN was checked, that the saved amount and terms are for this revision, and that the bill is not already paid. Marking a bill paid by hand needs the owner and the PIN, and it is refused when a payment is already stored. A paid stamp is written only when a pay run or a payment row already says the bill was paid. A payment row is written once. A backup restore copies the encrypted record. Rows from the backup file are imported history. They are not approvals.

An agent bill stores its label in a column the server can read. Every change of that column goes through the same machine with the real role, the real revision, and whether the PIN was checked. Filing a new invoice sets the first label. That insert is not an approval. Paid does not move again. The states are listed in `docs/STATE-MACHINES.md`.

## BUILD4 checks

Checked 2026-12-16, before the fixes commit. pip-audit on requirements.txt and betty_browser/requirements.txt reported no known vulnerabilities. There is no package.json, so npm audit does not apply. bandit -r reported no high findings. It reported medium B608 on a few UPDATE and IN-list builders in db.py. Those column names are keyword arguments from this code, and the values are bound parameters. The status list is a fixed tuple. They are not strings taken from a request.

A search of the tree found no personal name, personal email, home city, GitHub token, or private key. The demo sample login lives in the public sample module and is not saved as a record. Browser and app logs for a refused step record the status and the path only.

CSP is still default-src 'self' and script-src 'self', with no unsafe-inline. New state-changing routes: lock settings are signed-in, and raising the business max needs the Owner and the payment PIN; keep-awake is Owner-only; stopping a pay run is signed-in and limited to that business; a demo login write is refused before the PIN check. Record updates still check rev. A checked critical alert still needs the Owner and the payment PIN. Snooze does not clear a payment block. The service worker does not cache the app shell HTML. The build string was not changed in this pass.
