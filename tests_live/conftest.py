"""Live tests stay skipped until a URL and a test login are set."""

import os

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "live: deployed site with the real model")


def pytest_collection_modifyitems(config, items):
    url = os.environ.get("BETTY_LIVE_URL", "").strip()
    login = os.environ.get("BETTY_LIVE_KEY", "").strip() or os.environ.get("BETTY_LIVE_KEY_FILE", "").strip()
    if url and login:
        return
    skip = pytest.mark.skip(reason="Set BETTY_LIVE_URL and a test login (BETTY_LIVE_KEY or BETTY_LIVE_KEY_FILE)")
    for item in items:
        if item.get_closest_marker("chain"):
            continue
        item.add_marker(skip)
