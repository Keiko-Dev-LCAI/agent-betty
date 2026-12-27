"""Dated prices for the cost page and the developer guide.

The numbers live here. The README and the setup box repeat these sentences,
and a test fails if they drift. A price is never shown without the date it
was read. Today's Lightchain fee per job was not on the fee page when this
was written, so it is not copied in.
"""

from __future__ import annotations

import html

from demopolicy import DEMO_STAMP, STAMP_FEE

READ_ON = "2026-12-23"
RAILWAY_PLANS = "https://docs.railway.com/pricing/plans"
RAILWAY_PRICING = "https://railway.com/pricing"
FEE_PAGE = "https://lightscan.app/ai"

VISITOR = "Trying this demo does not charge you a fee."
NO_SUB = "No subscription to us, and no share of payments."
MAKERS = "Betty's makers never charge you or hold your money."
AI_LINE = (
    "your own Lightchain API key, with LCAI prepaid from your wallet. "
    "On 2026-12-15 the fee was 0.05 LCAI per job. "
    "One sample payment on 2026-12-16 used 3 jobs (0.15 LCAI). "
    "Today's fee is not copied here. Set a spend cap on the key."
)
SERVER_LINE = (
    "your own Railway account (Hobby is $5 a month and includes $5 of use, "
    "read on 2026-12-23; one measurement on 2026-12-17 was about $6.70 a month "
    "of use, so a copy that size costs a little over $5), or Docker on your own "
    "computer for $0 hosting."
)
MEASURE = (
    "One measurement, read on 2026-12-17 from a 7-day Railway estimate: "
    "the browser was about 549 MB, about $5.40 a month at that size, and the "
    "app was about 131 MB, about $1.30 a month. Together that is about $6.70 "
    "a month of usage."
)
RATES = (
    "Railway's usage prices, read on 2026-12-23: RAM $10 per GB per month, "
    "CPU $20 per vCPU per month, volume storage $0.15 per GB per month, "
    "outbound data $0.05 per GB."
)
FEES = (
    "Fees per job on 2026-12-15, from the Lightchain fee list: "
    "0.05, 0.06, 0.04, and 0.08 LCAI."
)
FEE_TODAY = "Today's fee was not read on 2026-12-23, so it is not shown as a current price."


def page_html() -> str:
    """Three short parts. Measurements, model names, and sources stay closed."""
    plans = html.escape(RAILWAY_PLANS, quote=True)
    pricing = html.escape(RAILWAY_PRICING, quote=True)
    fees = html.escape(FEE_PAGE, quote=True)
    parts = [
        "<h2>Trying this demo</h2>",
        f"<p>{html.escape(VISITOR)}</p>",
        f"<p>{html.escape(DEMO_STAMP)}</p>",
        f"<p>{html.escape(NO_SUB)} {html.escape(MAKERS)}</p>",
        "<h2>Running your own copy</h2>",
        (
            "<p>You pay for hosting. Hobby is $5 a month and includes $5 of use, "
            "read on 2026-12-23. One measurement on 2026-12-17 was about $6.70 a month "
            "of use, so a copy that size costs a little over $5. Docker on your own "
            "computer is $0 hosting.</p>"
        ),
        f"<p>{html.escape(STAMP_FEE)}</p>",
        "<h2>Betty's AI</h2>",
        (
            "<p>You pay Lightchain for the AI. On 2026-12-15 the fee was 0.05 LCAI per job. "
            "One sample payment on 2026-12-16 used 3 jobs (0.15 LCAI).</p>"
        ),
        "<details>",
        "<summary>Where these numbers come from</summary>",
        f"<p>Hosting: {html.escape(SERVER_LINE)}</p>",
        f"<p>{html.escape(MEASURE)}</p>",
        f"<p>{html.escape(RATES)}</p>",
        f"<p>Lightchain AI: {html.escape(AI_LINE)}</p>",
        f"<p>{html.escape(FEES)}</p>",
        f"<p>{html.escape(FEE_TODAY)}</p>",
        (
            f'<p>Sources, read on {html.escape(READ_ON)}: '
            f'<a href="{plans}" target="_blank" rel="noopener">Railway plan pages</a> '
            f'and <a href="{pricing}" target="_blank" rel="noopener">Railway prices</a>. '
            f'<a href="{fees}" target="_blank" rel="noopener">Lightchain fee list</a>.</p>'
        ),
        "</details>",
    ]
    return "".join(parts)
