# Bill and pay-run states

These are the moves in `machines.py`. The state name is the label on the screen. A move that is not listed is refused. Graphviz is not installed; this table is the diagram.

## Bills

An owner or an approver may move a bill. A pay needs the payment PIN and an approval at the bill's current revision. A settle needs that same approval and a successful submit. Paid, Practice, and Cancelled do not move.

| From | Move | To | Needs |
| --- | --- | --- | --- |
| Draft | Confirm | Unpaid | Owner |
| Draft | Throw away | Cancelled | Owner, or the person who added it |
| Unpaid | Submit | Waiting approval | Owner or approver |
| Unpaid | Review | Needs review | Owner or approver |
| Unpaid | Edit | Unpaid | Owner or approver |
| Unpaid | Cancel | Cancelled | Owner or approver |
| Waiting approval | Approve | Approved, waiting for Betty | Owner or approver, and the payment PIN |
| Waiting approval | Review | Needs review | Owner or approver |
| Waiting approval | Edit | Waiting approval | Owner or approver |
| Waiting approval | Cancel | Cancelled | Owner or approver |
| Approved, waiting for Betty | Pay | Paying | PIN, approval at this revision |
| Approved, waiting for Betty | Review | Needs review | Owner or approver |
| Approved, waiting for Betty | Edit | Waiting approval | Owner or approver |
| Approved, waiting for Betty | Cancel | Cancelled | Owner or approver |
| Paying | Settle | Paid | Submit succeeded, approval still current |
| Paying | Settle open | Paid, unconfirmed | Submit succeeded, approval still current |
| Paying | Stop or review | Needs review | Owner or approver |
| Paying | Cancel | Cancelled | Owner or approver |
| Paid, unconfirmed | Confirm receipt | Paid | Owner or approver |
| Paid, unconfirmed | Review | Needs review | Owner or approver |
| Paid, unconfirmed | Cancel | Cancelled | Owner or approver |
| Needs review | Submit or edit | Waiting approval | Owner or approver |
| Needs review | Cancel | Cancelled | Owner or approver |
| Approved, waiting for Betty | Hold to sign | Waiting to sign | Owner, PIN, approval at this revision |
| Not paid, check your wallet | Hold to sign | Waiting to sign | Owner, PIN, approval at this revision |
| Waiting to sign | Send | Sent, waiting for the chain | A matching transfer, or the owner recorded the hash after the PIN |
| Approved, waiting for Betty | Send | Sent, waiting for the chain | Owner, PIN, approval at this revision |
| Not paid, check your wallet | Send | Sent, waiting for the chain | Owner, PIN, approval at this revision |
| Waiting to sign | Release | Not paid, check your wallet | The sign window elapsed and nothing matched |
| Sent, waiting for the chain | Chain paid | Paid | The chain agrees with the payment |
| Sent, waiting for the chain | Chain review | Needs review | The chain does not agree |
| Approved, waiting for Betty | Receipt | Paid | The pay run finished and stored a receipt |
| Approved, waiting for Betty | Practice | Practice | Demo only. Owner, PIN, approval at this revision |

A company's own bill keeps the label in the encrypted record. The server does not read it. The browser does. On an approval the server checks the role, the vault key, the payment PIN, that the saved amount and terms are for this revision, and that the bill is not already paid. Marking paid by hand needs the owner and the PIN, and stops when a payment is already stored. A paid stamp is allowed only when a pay run or a payment row already says paid. A payment row is written once. A backup restore copies the encrypted record and does not turn imported log rows into approvals.

An agent bill stores the label in a column. Those changes use the table above. Filing a new invoice inserts Waiting approval. That insert is not an approval. A refused invoice is stored as refused and is not payable. Paid, Practice, and Cancelled do not move.

## Pay runs

An open run may move to another open state or to a finished state. A paid run may move only to needs review, which is how a later check on that same run is recorded. It does not go back to running. Stopped, done, and scheduled do not move. Cancelled, expired, timed out, and failed stay put unless a click was sent, which moves the run to interrupted.

Open states: starting, running, needs_you, confirm, submitted, interrupted, needs_review.

Finished states: paid, failed, stopped, cancelled, expired, done, scheduled, timed_out.
