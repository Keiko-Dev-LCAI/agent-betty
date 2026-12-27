"""One list of settings. The example file, the README, and the server use these defaults."""

from __future__ import annotations

# name, default shown in .env.example, default the server uses when the variable is empty
SETTINGS = (
    ("DEMO_PAY_RUNS_PER_WALLET_PER_DAY", "3", 3),
    ("DEMO_DAILY_JOB_CAP", "60", 60),
    ("DEMO_DAILY_LCAI_CAP", "8", 8),
    ("DEMO_FORM_FILLS_PER_WALLET_PER_DAY", "3", 3),
    ("DEMO_SUMMARIES_PER_WALLET_PER_DAY", "2", 2),
    ("PUBLIC_REPO_URL", "", None),
)

BROWSER_TOKEN_MIN = 16
