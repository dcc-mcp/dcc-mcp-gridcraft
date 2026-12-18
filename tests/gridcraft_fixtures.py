"""Original tiny scalar OOXML fixtures; no spreadsheet engine or vendor code."""

import io
import zipfile
from xml.sax.saxutils import escape

VALUES = [["Shot", "Frames", "Approved"], ["SH001", 120, True], ["SH002", 80, False]]
S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PR = "http://schemas.openxmlformats.org/package/2006/relationships"


def parts(values=None):
    values = VALUES if values is None else values
    strings = list(dict.fromkeys(v for row in values for v in row if isinstance(v, str)))
    rows = []
    for number, row in enumerate(values, 1):
        cells = []
        for col, value in enumerate(row):
            attrs = f'r="{chr(65 + col)}{number}"'
            if isinstance(value, str):
                attrs += ' t="s"'
                value = strings.index(value)
            elif isinstance(value, bool):
                attrs += ' t="b"'
                value = int(value)
            cells.append(f"<c {attrs}><v>{value}</v></c>")
        rows.append(f'<row r="{number}">{"".join(cells)}</row>')
    return {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{PR}"><Relationship Id="root" Type="{R}/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{S}" xmlns:r="{R}"><sheets><sheet name="Sheet1" '
        'sheetId="1" r:id="sheet"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{PR}"><Relationship Id="sheet" '
        f'Type="{R}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/sharedStrings.xml": f'<sst xmlns="{S}">'
        + "".join(f"<si><t>{escape(value)}</t></si>" for value in strings)
        + "</sst>",
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{S}"><dimension '
        f'ref="A1:{chr(64 + len(values[0]))}{len(values)}"/><sheetData>{"".join(rows)}</sheetData></worksheet>',
    }


def xlsx(values=None, changes=None):
    rows = parts(values)
    rows.update(changes or {})
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w") as archive:
        for name, value in rows.items():
            archive.writestr(name, value)
    return target.getvalue()
