"""Sample invoices for the test supplier. Not a real company."""

SAMPLE_USDOT = "3515936"


def dairy_invoice() -> str:
    return "\n".join([
        "INVOICE NO: ND-1042",
        "FROM: Northpier Dairy Co-op",
        "Cream 12.00",
        "Account: ND-300",
        "TOTAL 12.00",
    ])


def trucking_invoice(usdot: str = SAMPLE_USDOT) -> str:
    return "\n".join([
        "INVOICE NO: TR-3515936",
        "FROM: Northpier Dairy Co-op",
        "Linehaul 12.00",
        f"USDOT {usdot}",
        "Account: ND-300",
        "TOTAL 12.00",
    ])


def lcai_invoice(address: str) -> str:
    return "\n".join([
        "INVOICE NO: LCAI-8A",
        "FROM: Northpier Dairy Co-op",
        f"Pay to: {address}",
        "0.5 LCAI",
    ])
