"""A bounded formula-free scalar XLSX/CSV profile, not a spreadsheet engine."""

from __future__ import annotations

import csv
import io
import math
import re
import stat
import zipfile
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET

MAX_BYTES = 4 * 1024 * 1024
MAX_ROWS, MAX_COLS = 16, 8
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
TEXT = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}\Z")
CELL = re.compile(r"([A-H])([1-9]|1[0-6])\Z")
MEMBERS = {
    "[Content_Types].xml",
    "_rels/.rels",
    "docProps/core.xml",
    "docProps/app.xml",
    "xl/workbook.xml",
    "xl/_rels/workbook.xml.rels",
    "xl/styles.xml",
    "xl/theme/theme1.xml",
    "xl/sharedStrings.xml",
    "xl/worksheets/sheet1.xml",
}
RELATIONS = {
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument": "xl/workbook.xml",
    "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties": "docProps/core.xml",
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties": "docProps/app.xml",
    **{
        f"http://schemas.openxmlformats.org/officeDocument/2006/relationships/{kind}": part
        for kind, part in (
            ("worksheet", "xl/worksheets/sheet1.xml"),
            ("styles", "xl/styles.xml"),
            ("theme", "xl/theme/theme1.xml"),
            ("sharedStrings", "xl/sharedStrings.xml"),
        )
    },
}
ACTIVE = {
    "f",
    "definedName",
    "externalReference",
    "externalLink",
    "hyperlink",
    "connection",
    "queryTable",
    "oleObject",
    "control",
    "drawing",
    "legacyDrawing",
    "dataValidation",
    "conditionalFormatting",
    "embeddedObject",
    "extLst",
    "AlternateContent",
}


def scalar(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        if abs(value) > 1_000_000:
            raise ValueError("only finite integral numbers within one million are reviewed")
        return value
    if isinstance(value, float):
        if not math.isfinite(value) or value != int(value) or abs(value) > 1_000_000:
            raise ValueError("only finite integral numbers within one million are reviewed")
        return int(value)
    if (
        isinstance(value, str)
        and TEXT.fullmatch(value)
        and value.casefold()
        not in {
            "true",
            "false",
            "nan",
            "inf",
            "infinity",
        }
    ):
        return value
    raise ValueError("only safe text tokens, bounded integers and booleans are reviewed; formulas are disabled")


def table(values):
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_ROWS:
        raise ValueError("the scalar table requires one to sixteen rows")
    if not isinstance(values[0], list) or not 1 <= len(values[0]) <= MAX_COLS:
        raise ValueError("the scalar table requires one to eight columns")
    count = len(values[0])
    if any(not isinstance(row, list) or len(row) != count for row in values):
        raise ValueError("the scalar table must be rectangular")
    return [[scalar(value) for value in row] for row in values]


def same_values(actual, expected):
    actual, expected = table(actual), table(expected)
    if len(actual) != len(expected) or any(len(a) != len(b) for a, b in zip(actual, expected, strict=True)):
        raise ValueError("scalar table shape changed")
    for row, reference in zip(actual, expected, strict=True):
        if any(type(a) is not type(b) or a != b for a, b in zip(row, reference, strict=True)):
            raise ValueError("scalar values or cell types changed")
    return actual


def range_name(values):
    if len(values) == 1 and len(values[0]) == 1:
        return "A1"
    return f"A1:{chr(64 + len(values[0]))}{len(values)}"


def cell_position(value):
    match = CELL.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise ValueError("a bounded single A1 cell is required")
    return int(match[2]) - 1, ord(match[1]) - 65


def xml(data):
    if len(data) > 1024 * 1024:
        raise ValueError("XLSX XML exceeds one MiB")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("only UTF-8 XLSX XML is reviewed") from exc
    if "\0" in text or "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("DTD, entities and UTF-16/32 are outside this XLSX profile")
    encoding = re.search(r"<\?xml[^?]*\bencoding\s*=\s*['\"]([^'\"]+)['\"]", text, re.I)
    if encoding and encoding[1].lower().replace("_", "-") not in {"utf-8", "utf8"}:
        raise ValueError("only UTF-8 XLSX XML is reviewed")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("invalid XLSX XML") from exc
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > 24 or len(stack) > 4096:
            raise ValueError("XLSX XML nesting exceeds the scalar profile")
        if node.tag.rsplit("}", 1)[-1] in ACTIVE:
            raise ValueError("XLSX active, formula, linked or unreviewed content is disabled")
        stack.extend((child, depth + 1) for child in node)
    return root


def inspect_xlsx(data):
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_BYTES:
        raise ValueError("XLSX snapshot must be at most four MiB")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            rows = archive.infolist()
            names = [row.filename for row in rows]
            if not 1 <= len(rows) <= 32 or len(set(names)) != len(names) or set(names) - MEMBERS:
                raise ValueError("XLSX members are duplicate, unbounded or outside the passive profile")
            if not {
                "[Content_Types].xml",
                "_rels/.rels",
                "xl/workbook.xml",
                "xl/_rels/workbook.xml.rels",
                "xl/worksheets/sheet1.xml",
            } <= set(names):
                raise ValueError("XLSX is missing its reviewed package graph")
            if sum(row.file_size for row in rows) > MAX_BYTES:
                raise ValueError("expanded XLSX exceeds four MiB")
            roots = {}
            for row in rows:
                path = PurePosixPath(row.filename)
                if path.is_absolute() or ".." in path.parts or "\\" in row.orig_filename:
                    raise ValueError("unsafe XLSX package path")
                mode = stat.S_IFMT(row.external_attr >> 16)
                if mode not in {0, stat.S_IFREG} or row.flag_bits & 1 or row.file_size > 1024 * 1024:
                    raise ValueError("XLSX requires regular, unencrypted bounded XML members")
                roots[row.filename] = xml(archive.read(row))
    except (zipfile.BadZipFile, KeyError) as exc:
        raise ValueError("invalid XLSX package") from exc
    relations = {}
    types = roots["[Content_Types].xml"]
    content_ns = "{http://schemas.openxmlformats.org/package/2006/content-types}"
    if types.tag != content_ns + "Types":
        raise ValueError("invalid XLSX content type root")
    main_types = [node for node in types if node.get("PartName") == "/xl/workbook.xml"]
    if (
        len(main_types) != 1
        or main_types[0].tag != content_ns + "Override"
        or main_types[0].get("ContentType")
        != ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml")
    ):
        raise ValueError("macro-enabled or unknown workbook content type")
    for node in types:
        if node.tag not in {content_ns + "Default", content_ns + "Override"}:
            raise ValueError("unknown XLSX content type node")
        if any(word in node.get("ContentType", "").lower() for word in ("macro", "vba", "ole", "activex")):
            raise ValueError("active XLSX content type is disabled")
        if node.tag == content_ns + "Override" and node.get("PartName", "").lstrip("/") not in roots:
            raise ValueError("content type points outside the admitted package")
    for filename in ("_rels/.rels", "xl/_rels/workbook.xml.rels"):
        root = roots[filename]
        if root.tag != REL + "Relationships":
            raise ValueError("invalid relationship root")
        identifiers = {}
        base = PurePosixPath("xl") if filename.startswith("xl/") else PurePosixPath()
        for row in root:
            if row.tag != REL + "Relationship" or set(row.attrib) != {"Id", "Type", "Target"}:
                raise ValueError("external or unknown XLSX relationship")
            identifier, kind, target = (row.get(key) for key in ("Id", "Type", "Target"))
            if not identifier or identifier in identifiers or kind not in RELATIONS or not target:
                raise ValueError("ambiguous or unknown XLSX relationship")
            if any(char in target for char in (":", "\\", "?", "#")) or ".." in PurePosixPath(target).parts:
                raise ValueError("XLSX relationship escapes its package")
            resolved = target.lstrip("/") if target.startswith("/") else str(base / target)
            if resolved != RELATIONS[kind] or resolved not in roots:
                raise ValueError("XLSX relationship has an unreviewed target")
            if resolved in identifiers.values():
                raise ValueError("duplicate XLSX relationship target")
            identifiers[identifier] = resolved
        relations[filename] = identifiers
    if "xl/workbook.xml" not in relations["_rels/.rels"].values():
        raise ValueError("package root does not identify the reviewed workbook")
    workbook = roots["xl/workbook.xml"]
    workbook_nodes = {"workbook", "fileVersion", "workbookPr", "bookViews", "workbookView", "sheets", "sheet", "calcPr"}
    if any(node.tag not in {S + name for name in workbook_nodes} for node in workbook.iter()):
        raise ValueError("unreviewed workbook node")
    workbook_parents = {
        "workbook": {"fileVersion", "workbookPr", "bookViews", "sheets", "calcPr"},
        "bookViews": {"workbookView"},
        "sheets": {"sheet"},
    }
    for node in workbook.iter():
        if any(child.tag[len(S) :] not in workbook_parents.get(node.tag[len(S) :], set()) for child in node):
            raise ValueError("workbook nodes are outside their reviewed context")
    sheets = workbook.findall(S + "sheets/" + S + "sheet")
    if workbook.tag != S + "workbook" or len(sheets) != 1 or sheets[0].get("name") != "Sheet1":
        raise ValueError("exactly one default Sheet1 is reviewed")
    if relations["xl/_rels/workbook.xml.rels"].get(sheets[0].get(R + "id")) != "xl/worksheets/sheet1.xml":
        raise ValueError("workbook sheet relationship differs")
    strings = []
    if "xl/sharedStrings.xml" in roots:
        sst = roots["xl/sharedStrings.xml"]
        if sst.tag != S + "sst":
            raise ValueError("invalid shared string root")
        for row in sst:
            if row.tag != S + "si" or len(row) != 1 or row[0].tag != S + "t" or len(row[0]):
                raise ValueError("only plain shared strings are reviewed")
            strings.append(scalar(row[0].text or ""))
        if len(strings) > MAX_ROWS * MAX_COLS:
            raise ValueError("shared strings exceed the table bound")
    sheet = roots["xl/worksheets/sheet1.xml"]
    allowed = {
        "worksheet",
        "sheetPr",
        "outlinePr",
        "pageSetUpPr",
        "dimension",
        "sheetViews",
        "sheetView",
        "selection",
        "sheetFormatPr",
        "sheetData",
        "row",
        "c",
        "v",
        "is",
        "t",
        "pageMargins",
        "pageSetup",
        "printOptions",
    }
    if sheet.tag != S + "worksheet" or any(node.tag not in {S + name for name in allowed} for node in sheet.iter()):
        raise ValueError("unreviewed worksheet node")
    parents = {
        "worksheet": {
            "sheetPr",
            "dimension",
            "sheetViews",
            "sheetFormatPr",
            "sheetData",
            "pageMargins",
            "pageSetup",
            "printOptions",
        },
        "sheetPr": {"outlinePr", "pageSetUpPr"},
        "sheetViews": {"sheetView"},
        "sheetView": {"selection"},
        "sheetData": {"row"},
        "row": {"c"},
        "c": {"v", "is"},
        "is": {"t"},
    }
    for node in sheet.iter():
        local = node.tag[len(S) :]
        if any(child.tag[len(S) :] not in parents.get(local, set()) for child in node):
            raise ValueError("worksheet nodes are outside their reviewed context")
        if local not in {"v", "t"} and node.text and node.text.strip():
            raise ValueError("unreviewed worksheet text")
        if node.tail and node.tail.strip():
            raise ValueError("unreviewed worksheet trailing text")
    sheet_data = sheet.findall(S + "sheetData")
    if len(sheet_data) != 1:
        raise ValueError("one worksheet data section is required")
    result, seen = [], set()
    for row_number, row in enumerate(sheet_data[0], 1):
        if row.tag != S + "row" or row.get("r") != str(row_number) or row_number > MAX_ROWS:
            raise ValueError("worksheet rows must be bounded and consecutive")
        values = []
        for col, cell in enumerate(row):
            address = f"{chr(65 + col)}{row_number}"
            if cell.tag != S + "c" or cell.get("r") != address or address in seen or col >= MAX_COLS:
                raise ValueError("worksheet cells must be a consecutive bounded rectangle")
            if set(cell.attrib) - {"r", "t", "s"}:
                raise ValueError("unreviewed cell attributes")
            seen.add(address)
            kind = cell.get("t", "n")
            if len(cell) != 1:
                raise ValueError("each scalar cell requires exactly one value")
            child = cell[0]
            raw = child.text or ""
            if kind == "inlineStr" and child.tag == S + "is" and len(child) == 1 and child[0].tag == S + "t":
                value = scalar(child[0].text or "")
            elif child.tag == S + "v" and not len(child):
                if kind == "s" and raw.isdigit() and int(raw) < len(strings):
                    value = strings[int(raw)]
                elif kind == "b" and raw in {"0", "1"}:
                    value = raw == "1"
                elif kind == "n":
                    try:
                        value = scalar(float(raw))
                    except (ValueError, OverflowError) as exc:
                        raise ValueError("invalid bounded numeric cell") from exc
                else:
                    raise ValueError("formula, error or unreviewed cell type")
            else:
                raise ValueError("unreviewed scalar cell structure")
            values.append(value)
        result.append(values)
    values = table(result)
    dimension = sheet.findall(S + "dimension")
    if len(dimension) != 1 or dimension[0].get("ref") != range_name(values):
        raise ValueError("worksheet dimension differs from the scalar rectangle")
    return {"sheet": "Sheet1", "range": range_name(values), "values": values, "formula_free": True, "members": names}


def csv_bytes(values):
    values = table(values)
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerows([["TRUE" if v is True else "FALSE" if v is False else str(v) for v in row] for row in values])
    return output.getvalue().encode("utf-8")


def validate_export(data, extension, expected):
    if extension == ".xlsx":
        result = inspect_xlsx(data)
        same_values(result["values"], expected)
        return result
    if extension == ".csv" and isinstance(data, bytes) and len(data) <= MAX_BYTES and data == csv_bytes(expected):
        return {"bytes": len(data), "format": "csv", "formula_free": True}
    raise ValueError("export bytes differ from the exact admitted scalar XLSX/CSV contract")
