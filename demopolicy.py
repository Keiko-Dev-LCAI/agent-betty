"""One answer for whether a company's mode may use real money or an outside address.

A demo is refused unless a caller names its mode and the address is one this
copy already uses: the sample biller, the sample supplier, a read-only
Lightchain lookup, or a browser push service. A caller that omits its mode is
refused while this process is a demo. Any other mode keeps the old behavior.
"""

from __future__ import annotations

import os
from urllib.parse import urlparse

REFUSE_MONEY = "A demo does not make a real payment."
REFUSE_ADDRESS = "A demo does not reach that address."
# A demo stamp is practice. A copy you run still pays the network fee from the wallet.
DEMO_STAMP = "The receipt stamp is practice here. Nothing is written to Lightchain and nothing is paid."
STAMP_FEE = "The receipt stamp is optional. The wallet pays a small Lightchain network fee."
PRETEND_MONEY = "Pretend money. No real payment is made."

_PUSH_EXACT = {
    "fcm.googleapis.com",
    "updates.push.services.mozilla.com",
    "web.push.apple.com",
}
_LIGHTSCAN_HOST = "lightscan.app"
_DEFAULT_RPC_HOST = "rpc.mainnet.lightchain.ai"


class PolicyError(ValueError):
    """A refusal the caller can show. The message has no address and no amount."""


def deployment_mode() -> str:
    """The mode of this process. Empty means a self-hosted copy."""
    text = (os.environ.get("BETTY_MODE") or "").strip().lower()
    return text or "self-hosted"


def _named(mode) -> str | None:
    """The mode a caller actually passed. None and blank both mean it did not say."""
    if mode is None:
        return None
    text = str(mode).strip().lower()
    return text or None


def is_demo(mode=None) -> bool:
    """True when this caller said demo, or said nothing on a demo deployment."""
    named = _named(mode)
    if named is None:
        return deployment_mode() == "demo"
    return named == "demo"


def money_is_real(mode=None) -> bool:
    """False for a demo, including when the caller forgot to say which mode."""
    return not is_demo(mode)


def require_real_money(mode=None) -> None:
    """Stop before a route can return a payee, an amount to sign, or a signature request."""
    if not money_is_real(mode):
        raise PolicyError(REFUSE_MONEY)


def _host_of(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = "https://" + text
    try:
        host = urlparse(text).hostname or ""
    except ValueError:
        return ""
    return host.rstrip(".").lower()


def push_service(url: str) -> bool:
    """Browser push services only. Any other https address is refused."""
    parsed = urlparse(str(url or "").strip())
    if parsed.scheme != "https" or parsed.username or parsed.password:
        return False
    if parsed.port not in (None, 443):
        return False
    host = (parsed.hostname or "").rstrip(".").lower()
    if host in _PUSH_EXACT:
        return True
    if host.endswith(".notify.windows.com") and host != "notify.windows.com":
        return True
    if host.endswith(".push.apple.com") and host != "push.apple.com":
        return True
    return False


def sample_pay_hosts(sample_host: str) -> set[str]:
    """The sample site visitors are shown, plus earlier sample sites a desk already saved.

    SAMPLE_BILLER_ALSO is not shown. It only lets a desk that already has the
    old address keep paying it. The desk's own name is not added here.
    """
    primary = str(sample_host or "").strip().lower().rstrip(".")
    if not primary:
        return set()
    hosts = {primary}
    for part in (os.environ.get("SAMPLE_BILLER_ALSO") or "").split(","):
        host = _host_of(part)
        if host:
            hosts.add(host)
    return hosts


def _demo_hosts() -> set[str]:
    """Hosts a demo may reach, taken from the settings this copy already has."""
    hosts = set()
    for key in ("SAMPLE_BILLER_HOST", "SAMPLE_BILLER_ORIGIN", "SUPPLIER_PUBLIC_URL"):
        host = _host_of(os.environ.get(key) or "")
        if host:
            hosts.add(host)
    hosts.update(sample_pay_hosts(_host_of(os.environ.get("SAMPLE_BILLER_HOST") or "")))
    rpc = (os.environ.get("LIGHTCHAIN_RPC") or "").strip()
    hosts.add(_host_of(rpc) if rpc else _DEFAULT_RPC_HOST)
    hosts.add(_LIGHTSCAN_HOST)
    return hosts


def address_allowed(mode, url) -> bool:
    """Whether this server may open this address for this mode.

    Omitting the mode is refused on a demo deployment, even for an allowed host.
    A named non-demo mode is allowed here; the fetch still refuses private hosts.
    """
    named = _named(mode)
    if named is None:
        if deployment_mode() == "demo":
            return False
        return True
    if named != "demo":
        return True
    if push_service(url):
        return True
    host = _host_of(url)
    return bool(host) and host in _demo_hosts()


def require_address(mode, url) -> None:
    if not address_allowed(mode, url):
        raise PolicyError(REFUSE_ADDRESS)


def demo_pay_block(mode, host: str, sample_host: str) -> str:
    """The pay-run sample rule. Empty when this host may be paid."""
    if not is_demo(mode):
        return ""
    allowed = sample_pay_hosts(sample_host)
    if not allowed:
        return "The sample biller is off."
    if str(host or "").strip().lower().rstrip(".") not in allowed:
        return "Demo mode can only pay the sample biller."
    return ""
