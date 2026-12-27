"""A setting one test writes on the process does not stay for the next test."""

import os


def test_a_test_can_point_the_sample_host_at_loopback(monkeypatch):
    os.environ["SAMPLE_BILLER_HOST"] = "127.0.0.1"
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "biller.test")
    assert os.environ["SAMPLE_BILLER_HOST"] == "biller.test"
    assert os.environ["BETTY_MODE"] == "demo"


def test_the_next_test_does_not_keep_that_host():
    assert os.environ.get("SAMPLE_BILLER_HOST", "") == ""
    assert os.environ["BETTY_MODE"] == "self-hosted"
