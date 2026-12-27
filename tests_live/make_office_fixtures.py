"""Build the ten office-sheet fixtures. Fake shops only. Not used by unit tests."""

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent / "fixtures"

ITEMS = [
    ("Oak dining set", "OAK-1042", "1299.00", "640.00", "Bramble Mill"),
    ("Grey sectional sofa", "SOF-44", "1899.00", "900.00", "Bramble Mill"),
    ("Pine bookcase", "PIN-17", "240.00", "90.00", "Bramble Mill"),
    ("Walnut desk", "WAL-8", "860.00", "410.00", "Bramble Mill"),
    ("Linen armchair", "ARM-220", "420.00", "160.00", "Bramble Mill"),
    ("Brass hinge", "HNG-15", "8.50", "2.10", "North Latch"),
    ("Oak dowel", "DOW-3", "1.25", "0.30", "North Latch"),
    ("Steel bracket", "BRK-90", "6.40", "1.80", "North Latch"),
    ("Cedar candle", "CED-2", "18.00", "4.50", "Giftwell Supply"),
    ("Glass ornament", "ORN-11", "12.00", "3.00", "Giftwell Supply"),
]


def col_name(index):
    n = index + 1
    out = ""
    while n:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


def cell(ref, value, kind="s", style=""):
    s = f' s="{style}"' if style else ""
    if kind == "n":
        return f'<c r="{ref}"{s}><v>{value}</v></c>'
    if kind == "f":
        formula, cached = value
        return f'<c r="{ref}"{s}><f>{escape(formula)}</f><v>{cached}</v></c>'
    return f'<c r="{ref}"{s} t="inlineStr"><is><t>{escape(str(value))}</t></is></c>'


def sheet_xml(rows, merges=None):
    body = []
    for r, line in enumerate(rows, start=1):
        bits = []
        for c, item in enumerate(line):
            if item is None or item == "":
                continue
            if isinstance(item, tuple):
                kind, value = item[0], item[1]
                style = item[2] if len(item) > 2 else ""
                bits.append(cell(f"{col_name(c)}{r}", value, kind, style))
            else:
                bits.append(cell(f"{col_name(c)}{r}", item))
        if bits:
            body.append(f'<row r="{r}">{"".join(bits)}</row>')
    merge = ""
    if merges:
        inner = "".join(f'<mergeCell ref="{ref}"/>' for ref in merges)
        merge = f'<mergeCells count="{len(merges)}">{inner}</mergeCells>'
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(body)}</sheetData>{merge}</worksheet>"
    )


def content_types(sheet_count):
    sheets = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, sheet_count + 1)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        f"{sheets}</Types>"
    )


STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
    '<font><b/><sz val="14"/><name val="Calibri"/></font></fonts>'
    '<fills count="2"><fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill></fills>'
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
    "</styleSheet>"
)


def workbook(names):
    sheets = "".join(
        f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
        for i, name in enumerate(names, start=1)
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{sheets}</sheets></workbook>"
    )
    rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>']
    rels.append('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">')
    for i in range(1, len(names) + 1):
        rels.append(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
        )
    rels.append(
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    )
    rels.append("</Relationships>")
    root = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    return xml, "".join(rels), root


def write_xlsx(path, sheets):
    names = [name for name, _xml in sheets]
    book, book_rels, root = workbook(names)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zipped:
        zipped.writestr("[Content_Types].xml", content_types(len(sheets)))
        zipped.writestr("_rels/.rels", root)
        zipped.writestr("xl/workbook.xml", book)
        zipped.writestr("xl/_rels/workbook.xml.rels", book_rels)
        zipped.writestr("xl/styles.xml", STYLES)
        for index, (_name, xml) in enumerate(sheets, start=1):
            zipped.writestr(f"xl/worksheets/sheet{index}.xml", xml)


def inventory_sheet(location, counts):
    header = ["Item", "Code", "On hand", "On order", "Reorder", "Where", "Cost", "Price", "Supplier", "Expected"]
    rows = [
        [("s", "Floor count", "1")] + [None] * 9,
        [None] * 10,
        [None] * 10,
        header,
    ]
    start = 5
    for offset, (name, code, price, cost, supplier) in enumerate(ITEMS):
        on_hand, on_order, reorder, expected = counts[offset]
        rows.append([
            name, code,
            ("n", on_hand), ("n", on_order), ("n", reorder),
            location, ("n", cost), ("n", price), supplier, expected,
        ])
    last = start + len(ITEMS) - 1
    total = sum(int(row[0]) for row in counts)
    rows.append([
        "Totals", None,
        ("f", (f"SUM(C{start}:C{last})", str(total)), "1"),
    ])
    return rows


def q7():
    main_counts = [
        ("3", "6", "2", "2026-01-08"),
        ("0", "2", "1", "2026-01-15"),
        ("8", "0", "4", ""),
        ("2", "1", "2", "2026-02-01"),
        ("5", "0", "2", ""),
        ("40", "20", "24", "2026-01-20"),
        ("120", "0", "50", ""),
        ("15", "10", "12", "2026-01-28"),
        ("22", "0", "10", ""),
        ("30", "0", "12", ""),
    ]
    warehouse = [
        ("12", "0", "4", ""),
        ("4", "0", "1", ""),
        ("6", "0", "2", ""),
        ("1", "0", "1", ""),
        ("3", "0", "1", ""),
        ("80", "0", "20", ""),
        ("200", "0", "40", ""),
        ("25", "0", "10", ""),
        ("40", "0", "8", ""),
        ("18", "0", "6", ""),
    ]
    write_xlsx(OUT / "q7.xlsx", [
        ("Main Store", sheet_xml(inventory_sheet("Main Store", main_counts), ["A1:J1"])),
        ("Warehouse", sheet_xml(inventory_sheet("Warehouse", warehouse), ["A1:J1"])),
    ])


def m2():
    lines = ["Item;Code;Qty Avl;Re-ord @;Sell $"]
    for name, code, price, _cost, _supplier in ITEMS:
        lines.append(f"{name};{code};9;3;{price}")
    (OUT / "m2.csv").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")


def p4():
    rows = [[name, code, ("n", price)] for name, code, price, _cost, _supplier in ITEMS]
    write_xlsx(OUT / "p4.xlsx", [("Sheet1", sheet_xml(rows))])


def d9():
    rows = [["When", "Item", "Qty", "Amount", "Who"]]
    formats = []
    for i in range(5000):
        name, _code, price, _cost, _supplier = ITEMS[i % len(ITEMS)]
        month = (i % 12) + 1
        day = (i % 27) + 1
        if i % 3 == 0:
            stamp = f"2026-{month:02d}-{day:02d}"
        elif i % 3 == 1:
            stamp = f"{month}/{day}/2026"
        else:
            stamp = f"Jan {day}, 2026" if month == 1 else f"{month}/{day}/26"
        qty = (i % 5) + 1
        amount = f"{(float(price) * qty):.2f}"
        rows.append([stamp, name, ("n", str(qty)), ("n", amount), "Walk-up"])
        formats.append(stamp)
    write_xlsx(OUT / "d9.xlsx", [("Log", sheet_xml(rows))])


def w3():
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    sheets = []
    for year, scale in (("2024", 10), ("2025", 12)):
        rows = [[f"Year {year}"], ["Item", *months, "Total"]]
        for index, (name, _code, price, _cost, _supplier) in enumerate(ITEMS):
            values = [str((index + 1) * scale + month) for month in range(1, 13)]
            total = str(sum(int(value) for value in values))
            rows.append([name, *[("n", value) for value in values], ("n", total, "1")])
        sheets.append((year, sheet_xml(rows, ["A1:N1"])))
    write_xlsx(OUT / "w3.xlsx", sheets)


def y8():
    lines = ["Year;Furniture;Hardware;Gifts", "2024;42000.00;18000.00;9000.00", "2025;46000.00;21000.00;11000.00"]
    (OUT / "y8.csv").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")


def v1():
    header = ["Vendor", "Website", "Account", "Rep", "Phone", "Email", "Terms", "Notes"]
    rows = [header, [
        "Bramble Mill", "https://bramble-mill.example", "VL-884821", "Ada Quinn",
        "(217) 555-0142", "ada.quinn@bramble-mill.example", "Net 30", "Ships oak and pine",
    ], [
        "North Latch", "https://northlatch.example", "AC-22994821", "Cam Ruiz",
        "(217) 555-0190", "cam.ruiz@northlatch.example", "Net 15", "Hinges and brackets",
    ], [
        "Giftwell Supply", "https://giftwell.example", "GW-10019482", "Lea Moss",
        "(217) 555-0166", "lea.moss@giftwell.example", "Net 30", "Candles and ornaments",
    ], [
        "Copper Lantern", "https://copper-lantern.example", "CL-552190", "Ned Park",
        "(217) 555-0177", "ned.park@copper-lantern.example", "Due on receipt", "Small metal goods",
    ], [
        "Meadow Crate", "https://meadowcrate.example", "MC-448821", "Rae Kim",
        "(217) 555-0188", "rae.kim@meadowcrate.example", "Net 30", "Crates and packing",
    ]]
    write_xlsx(OUT / "v1.xlsx", [("List", sheet_xml(rows))])


def c6():
    header = ["Name", "Role", "Vendor", "Phone", "Email", "Notes"]
    rows = [header, [
        "Ada Quinn", "Sales rep", "Bramble Mill", "(217) 555-0142", "ada.quinn@bramble-mill.example", "Asks before a rush order",
    ], [
        "Cam Ruiz", "Account rep", "North Latch", "(217) 555-0190", "cam.ruiz@northlatch.example", "Knows the hinge sizes",
    ], [
        "Lea Moss", "Sales rep", "Giftwell Supply", "(217) 555-0166", "lea.moss@giftwell.example", "Seasonal gifts",
    ], [
        "Nia Cole", "Delivery driver", "", "(217) 555-0133", "nia.cole@example.com", "Tuesday route",
    ], [
        "Sol Peck", "Delivery driver", "", "(217) 555-0121", "sol.peck@example.com", "Thursday route",
    ]]
    write_xlsx(OUT / "c6.xlsx", [("People", sheet_xml(rows))])


def o5():
    header = ["Item", "Code", "On order", "Expected", "Supplier", "Notes"]
    rows = [header, [
        "Oak dining set", "OAK-1042", ("n", "6"), "2026-01-08", "Bramble Mill", "For the main store",
    ], [
        "Grey sectional sofa", "SOF-44", ("n", "2"), "2026-01-15", "Bramble Mill", "Showroom sample",
    ], [
        "Brass hinge", "HNG-15", ("n", "20"), "2026-01-20", "North Latch", "Pack of hinges",
    ], [
        "Steel bracket", "BRK-90", ("n", "10"), "2026-01-28", "North Latch", "",
    ]]
    write_xlsx(OUT / "o5.xlsx", [("Open", sheet_xml(rows))])


def s0():
    header = ["Person", "Mon", "Tue", "Wed", "Thu", "Fri", "Notes"]
    rows = [
        ["Shop hours"],
        header,
        ["Nia Cole", "8-4", "8-4", "off", "8-4", "8-12", "Driver"],
        ["Sol Peck", "off", "10-6", "10-6", "10-6", "10-6", "Driver"],
        ["Ada Quinn", "9-5", "9-5", "9-5", "9-5", "9-1", "Floor"],
    ]
    write_xlsx(OUT / "s0.xlsx", [("Week", sheet_xml(rows, ["A1:G1"]))])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    q7()
    m2()
    p4()
    d9()
    w3()
    y8()
    v1()
    c6()
    o5()
    s0()
    for path in sorted(OUT.iterdir()):
        print(f"{path.name} {path.stat().st_size}")


if __name__ == "__main__":
    main()
