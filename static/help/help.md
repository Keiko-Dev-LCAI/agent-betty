Pretend money. No real payment is made. The pay steps below describe a copy you run yourself.

## Dashboard

The Dashboard shows bills you can already open. Setup progress stays here until the Owner finishes it.

## Bills

Bills lists every invoice. Open a bill to see the amount, the pay site, and Pay now. Betty stops once before paying. Check the payee and amount, then Confirm with your payment PIN.

## Approvals

Approvals lists bills waiting for a person. Approve asks for the payment PIN. An Approver cannot approve over the limit set in Settings.

## Vendors

Vendors holds the company you pay. On a copy you run yourself, the pay site is the vendor's own website. The public demo does not open a real vendor site. Betty does not copy vendor rows into Contacts.

## Contacts

Contacts holds employees, websites, and other notes. Search is at the top. Export CSV asks for the payment PIN. The server does not receive the rows.

## Rules and policies

Rules & Policies are guidance. They can warn on a bill. They do not change a PIN, a spending limit, or a payment. The Owner edits them.

## Messages

Messages is the team inbox. Betty updates use bill ids. A message cannot pay a bill. Email and SMS are not built.

## Team

Add an Approver from Team. The Owner enters the person's wallet and the payment PIN. The new person signs in with that wallet, sees Join and the company name, and accepts or declines. That answer uses a one-time server nonce that names the invite. The Owner then shares access. Until the key is shared, Team shows that the person needs the key.

## Settings

Settings is split into tabs: Business, Security, Approvals, Betty & AI, Other AI agents, Bills setup, Briefing & reports, Receipts, Backup & demo, and Office spreadsheets. The address looks like #/settings/security.

## Office spreadsheets

Office spreadsheets need Chrome or Edge on a computer. The Owner connects one folder. Betty reads .xlsx, .xls, and .csv files in that folder and one level of folders inside it. The workbook stays on that computer. The server does not store the file. Ask sends the matching rows to the AI service. Stock search uses the sheets the Owner saved. Writing a number back is off until the Owner turns it on. A website becomes a pay site only after the Owner says so on the vendor page.

## Papers

Papers are kept in drawers. On a copy you run yourself, a file you add stays locked in the browser. The public demo shows sample papers only and does not keep a paper you add. A poor scan or handwriting may need a few words added. Betty can miss a line. Search uses the words already read on this device.

## Backup

Download an encrypted backup from Settings, Backup & demo. It asks for the payment PIN. Restore replaces this company only when no payment has been logged. Without a second owner or a next person who has accepted, nobody can open the company's records if the wallet is lost. Betty does not survive an unpaid hosting account with no usable backup.

## Ask Betty

Ask Betty answers from the records already open in this browser, the office rows saved on this computer, or from this help file. Your question and the matching bills, contacts and sheet rows are sent to the AI service. When a question matches a paper you can open, those matching lines are sent too, with the paper name and the page. Taxes, new hire papers, accident reports, and unemployment claims are left out until the owner turns that drawer on. It cannot pay, approve, delete, or send a message. Every number in an office answer is checked against those rows. A calendar week is Monday through Sunday. Next week is the following Monday through Sunday. A weekday counted forward starts tomorrow. A question about a span of days lists every matching row in that span, with the count.

## Betty and other AI agents

Works today:
On a copy you run yourself, Betty works with your vendors' websites using her own browser. The public demo pays only the sample biller. She never pays without your tap and PIN.
Other AI agents can send Betty invoices and ask if they're paid, using A2A, the open agent-to-agent standard. Betty still never pays without your tap and PIN.
On a copy you run yourself, Betty can pay another AI agent a few cents in USDC to double-check a bill, and shows you the proof on Base. On the public demo that check is practice and no USDC is sent.

Coming next (planned, not built yet):
- Supply ordering and invoice matching through Amazon Business (needs Amazon's approval).
- A Lightchain .lcai agent name once Lightchain opens registration.
