"""Independent fixed original-shot oracles; no production adapter imports."""

import csv
import io
import json
import math
import zipfile
from xml.etree import ElementTree as ET

VALUES = [["Shot", "Frames", "Approved"], ["SH001", 120, True], ["SH002", 80, False]]
CSV = b"Shot,Frames,Approved\r\nSH001,120,TRUE\r\nSH002,80,FALSE\r\n"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def scalar_equal(actual, expected):
    if isinstance(expected, bool):
        return type(actual) is bool and actual is expected
    if isinstance(expected, str):
        return type(actual) is str and actual == expected
    return type(actual) in {float, int} and math.isfinite(actual) and actual == expected


def readback(payload):
    require(payload.get("range") == "A1:C3" and payload.get("sheet") == "Sheet1", "native table address differs")
    values = payload.get("values")
    require(isinstance(values, list) and len(values) == 3, "native table row count differs")
    for row, expected in zip(values, VALUES, strict=True):
        require(isinstance(row, list) and len(row) == 3, "native table column count differs")
        require(all(scalar_equal(a, b) for a, b in zip(row, expected, strict=True)), "native values or types differ")
    require(values[1][1] + values[2][1] == 200, "original shot frame count differs")
    return {"values": values, "frame_total": 200, "formula_evaluation_used": False}


def cell(payload, address):
    expected = VALUES[int(address[1:]) - 1][ord(address[0]) - 65]
    kind = "boolean" if isinstance(expected, bool) else "text" if isinstance(expected, str) else "number"
    require(payload.get("cell") == address and payload.get("type") == kind, "native scalar cell type/address differs")
    require(scalar_equal(payload.get("value"), expected), "native scalar cell value differs")
    require("formula" in payload and payload["formula"] is None, "formula-free cell proof missing")


def native_json(result):
    require(result.get("ok") is True and result.get("outcome") == "completed", "native tool did not complete")
    raw = result["native"]
    require(not raw.get("isError"), "native tool reported error")
    texts = [row["text"] for row in raw.get("content", []) if row.get("type") == "text"]
    require(len(texts) == 1, "one native JSON text reply required")
    payload = json.loads(texts[0])
    require(isinstance(payload, dict), "native JSON object required")
    return payload


def inspect_xlsx(path):
    require(path.stat().st_size <= 4 * 1024 * 1024, "native workbook exceeds case bound")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        names = [row.filename for row in entries]
        require(len(names) == len(set(names)) and len(names) <= 32, "ambiguous workbook members")
        require(sum(row.file_size for row in entries) <= 4 * 1024 * 1024, "workbook expansion exceeds case bound")
        require(
            not any(
                any(
                    token in name.lower()
                    for token in (
                        "externallink",
                        "vbaproject",
                        "connections",
                        "querytable",
                        "drawing",
                        "embeddings",
                    )
                )
                for name in names
            ),
            "workbook contains external or active material",
        )
        roots = {}
        for name in names:
            raw = archive.read(name)
            require(len(raw) <= 1024 * 1024, "workbook XML member exceeds case bound")
            text = raw.decode("utf-8-sig")
            require(
                "\0" not in text and "<!DOCTYPE" not in text.upper() and "<!ENTITY" not in text.upper(),
                "unsafe XML declaration in case workbook",
            )
            root = ET.fromstring(text)
            require(
                not any(
                    node.tag.rsplit("}", 1)[-1] in {"f", "definedName", "hyperlink", "externalReference"}
                    for node in root.iter()
                ),
                "workbook contains formulas or linked definitions",
            )
            roots[name] = root
        workbook = roots["xl/workbook.xml"]
        sheets = workbook.findall(NS + "sheets/" + NS + "sheet")
        require(len(sheets) == 1 and sheets[0].get("name") == "Sheet1", "original workbook sheet differs")
        sst = roots["xl/sharedStrings.xml"]
        strings = ["".join(row.itertext()) for row in sst.findall(NS + "si")]
        sheet = roots["xl/worksheets/sheet1.xml"]
        require(sheet.find(NS + "dimension").get("ref") == "A1:C3", "workbook rectangle differs")
        cells = sheet.findall(NS + "sheetData/" + NS + "row/" + NS + "c")
        require(len(cells) == 9, "workbook must contain exactly nine scalar cells")
        addresses = set()
        for item in cells:
            address = item.get("r")
            require(
                address not in addresses and address in {f"{col}{row}" for row in range(1, 4) for col in "ABC"},
                "workbook scalar coordinates differ",
            )
            addresses.add(address)
            expected = VALUES[int(address[1]) - 1][ord(address[0]) - 65]
            raw = item.find(NS + "v").text
            if isinstance(expected, bool):
                require(item.get("t") == "b" and raw == str(int(expected)), "OOXML Boolean type/value differs")
            elif isinstance(expected, str):
                require(item.get("t") == "s" and strings[int(raw)] == expected, "OOXML shared string differs")
            else:
                require(item.get("t", "n") == "n" and float(raw) == expected, "OOXML numeric type/value differs")
    return {
        "sheet": "Sheet1",
        "range": "A1:C3",
        "cells": 9,
        "exact_scalar_types": True,
        "formula_count": 0,
        "frame_total": 200,
        "excel_consumer_verified": False,
    }


def inspect_csv(path):
    raw = path.read_bytes()
    require(raw == CSV, "exact CSV values/types/display/CRLF/final CRLF differ")
    parsed = list(csv.reader(io.StringIO(raw.decode("utf-8"), newline="")))
    require(
        parsed == [["Shot", "Frames", "Approved"], ["SH001", "120", "TRUE"], ["SH002", "80", "FALSE"]],
        "independent CSV parser differs",
    )
    return {"rows": 3, "columns": 3, "exact_bytes": True, "booleans_as_display_text": True}
