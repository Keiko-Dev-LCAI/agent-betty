# Agent Betty notice

Version 2026-12-26-a. This is the notice for every copy. The demo site adds a short demo section, which is not part of this file.

## In short

Agent Betty is a program. You run your own copy, or you use a copy someone else runs. It can pay a bill on a website only after you approve it and confirm the amount. It is not a bank, and the people who wrote it do not hold your money. A payment you confirm is yours, even if it is wrong. Read the sections below. The last section is the technical list of what is stored.

## 1. What Agent Betty is

Agent Betty is open-source software released under the MIT License. You run it yourself, with your own Lightchain API key. This build keeps a business's vendors, bills, approvals, logins, and history. Those records are encrypted in the browser before they are saved. Betty's browser logs in to a vendor's own website and pays only after you approve and confirm. The demo runs real Lightchain AIVM jobs and can only pay the sample biller.

Your question and the matching bills, contacts and sheet rows are sent to the AI service. When a question matches a paper you can open, those matching lines are sent too, with the paper name and the page. Taxes, new hire papers, accident reports, and unemployment claims are left out until the owner turns that drawer on. A pay run, a check, and an autopay run send that vendor's username and password for the run. A form fill sends the login for that form. Saving a vendor sends the pay site. Approving a bill sends the amount and the terms digest. An invoice from another agent arrives as the text that agent sent. The saved records stay encrypted. The server does not keep the Ask answer.

Saved bills, vendors, logins, and notes are locked in your browser before they are saved. The server can still see who is signed in, their role, spending limits, and an invoice another program sent. The last section lists what the server stores in the clear.

A paper you add on your own copy stays locked in the browser. A poor scan or handwriting may need a few words added. Betty can miss a line.

Agent Betty is software, not a service. The authors and contributors don't run your copy, can't see your bills, logins, PINs, or payments, and never hold your money. Agent Betty is not a bank, money transmitter, payment processor, or financial, tax, or legal adviser.

## 2. You run your copy

Whoever installs and runs a copy is its operator and is responsible for the server, the hosting account, the .env settings, the Lightchain API key and its LCAI balance and spending cap, updates, backups, and security. Lightchain job fees and hosting bills are yours. Security fixes only help copies that install them. If you let other people use your copy, you are responsible to them.

## 3. Betty acts on your instructions

Every check and every payment Betty is built to make is done for you, by your choice, and counts as your own action. You approve a bill with your payment PIN. Betty stops once before paying. Check the payee and amount, then Confirm with your payment PIN. A payment you confirm is authorized by you even if it turns out wrong. Check the payee and the amount first. AI can misread a page. The spending limit is a safety feature, not a promise.

If you turn on outside AI agents, Betty sends them only the text shown on the confirm screen.

Agent Betty is for businesses. The owner is responsible for every member they add, every role, and every payment a member requests or a manager approves, including payments requested through the API.

## 4. Your wallet, logins, and PINs

Saved logins are encrypted with a key from your wallet. This build unlocks them in your browser after you unlock this device, and wipes them from memory when the screen locks or you log off. For one pay run, the browser decrypts that vendor's saved login and sends it to the app over HTTPS. The app holds it in memory for that run and wipes it at the end. You handle a code the site asks for. The app does not keep that code. You alone are responsible for your wallet, recovery phrase, device, and PINs. Nobody else gets your recovery phrase or your PINs. Without a second owner or a next person who has accepted, nobody can open the company's records if the wallet is lost.

## 5. Payments made with your login may not be refundable as fraud

When you give Betty your login and approve a payment, your bank or card company will likely treat it as a payment you authorized. Under US banking rules (Regulation E), a payment made by someone you gave your login to is generally not "unauthorized," so you may not be able to dispute it as fraud. Wrong, duplicate, or late payments are fixed between you and the company you paid, using the receipt Betty saved.

## 6. Other websites

Betty is built to use other companies' websites (banks, billers, vendors, carriers). Pay now can log in to a site you saved. The authors don't control those websites. Some websites' terms don't allow automated logins or bots. Checking that, and accepting what happens (including a locked or closed account), is up to you.

## 7. No advice

Alerts in this build come from rules in the app, not from an AI model. Trends and anything a later AI reply says are information only and can be wrong or incomplete. They are not financial, investment, tax, accounting, or legal advice. Betty may miss a bill or a problem. You are still responsible for paying your bills on time and checking your accounts.

## 8. Don't misuse it

Don't use Agent Betty for anything illegal, to pay for illegal goods, to launder money, to evade sanctions, to log in to accounts you're not allowed to use, or to attack or get around any site's security.

## 9. As is, no warranty (MIT)

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, express or implied, including merchantability, fitness for a particular purpose, and non-infringement. The authors don't promise that Betty will read any page correctly, pay correctly or on time, find every problem, or work on any website. This repeats the MIT License, which governs the code.

## 10. Limit of liability

To the fullest extent the law allows, the authors and contributors are not liable for any claim, damages, or other liability, including lost money, late fees, penalties, lost data, or locked accounts, arising from the software or its use, however caused. Some places don't allow some of these limits; then they apply as far as the law allows. Nothing here limits liability that the law says can't be limited.

## 11. You protect the authors

If someone makes a claim against the authors because of how you ran or used your copy (payments you approved, logins you saved, people you let use it, or breaking a law or a website's terms), you agree to cover the authors' resulting losses and reasonable costs, to the extent the law allows.

## 12. Changes

New versions may change this notice. The first-run screen asks you to agree again when it does.

## Technical details of what is stored

Bill terms stored on the server are: business_id, bill_id, rev, amount_cents, terms_digest, vendor_id, due_date. The due date is kept for the duplicate-bill window and the auto-approve reminder. The terms digest is an HMAC under a key derived from the business vault key. It covers the payee, the invoice key, the pay-site host, and an account fingerprint. The server cannot read those four back. An approval promise stores the amount and that digest. A pay run holds the payee and the invoice in memory so Betty can type them, and does not write them into a table. Other plaintext the server keeps: ids, wallet addresses, roles, public keys, wrapped keys, timestamps, spending limits, PIN hashes, lockout counters, activity action codes and target ids, vendor pay fingerprints, and invoices another agent sent (invoice number, amount, pay-to, and status).
