import io
import zipfile

import pytest
from gridcraft_fixtures import VALUES, parts, xlsx

from dcc_mcp_gridcraft import admission as a


def test_original_table_retains_text_numbers_and_booleans_in_passive_xlsx_and_exact_csv():
    assert a.inspect_xlsx(xlsx())["values"] == VALUES
    assert a.validate_export(xlsx(), ".xlsx", VALUES)["formula_free"] is True
    expected = b"Shot,Frames,Approved\r\nSH001,120,TRUE\r\nSH002,80,FALSE\r\n"
    assert a.csv_bytes(VALUES) == expected
    assert a.validate_export(expected, ".csv", VALUES)["formula_free"] is True


@pytest.mark.parametrize(
    "value",
    [
        "=WEBSERVICE(x)",
        "+1",
        "-1",
        "@A1",
        "TRUE",
        "12",
        "2026-01-01",
        "http_url/",
        "a\tb",
        "NaN",
        "#REF!",
        None,
        1.25,
        float("nan"),
        float("inf"),
        1_000_001,
    ],
)
def test_formula_coercion_network_tokens_and_unbounded_scalars_are_refused(value):
    with pytest.raises(ValueError):
        a.table([[value]])


def test_numeric_one_cannot_impersonate_a_boolean():
    with pytest.raises(ValueError, match="types changed"):
        a.same_values([[1]], [[True]])
    with pytest.raises(ValueError):
        a.validate_export(xlsx(), ".xlsx", [["Shot", "Frames", "Approved"], ["SH001", 120, 1], ["SH002", 80, False]])


@pytest.mark.parametrize("values", [[], [[]], [["A"], ["B", "C"]], [["A"]] * 17, [["A"] * 9]])
def test_table_shape_is_bounded_and_rectangular(values):
    with pytest.raises(ValueError):
        a.table(values)


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "utf-16-be", "utf-32", "utf-32-le", "utf-32-be"])
def test_encoded_entity_declarations_cannot_bypass_xml_admission(encoding):
    with pytest.raises(ValueError):
        a.xml('<!DOCTYPE x [<!ENTITY boom "value">]><x>&boom;</x>'.encode(encoding))


@pytest.mark.parametrize("mutation", ["formula", "external", "macro", "duplicate_relation", "extra_sheet", "dimension"])
def test_active_ambiguous_and_changed_workbook_packages_are_refused(mutation):
    entries = parts()
    if mutation == "formula":
        entries["xl/worksheets/sheet1.xml"] = entries["xl/worksheets/sheet1.xml"].replace(
            "<v>120</v>", "<f>WEBSERVICE(x)</f><v>120</v>"
        )
    if mutation == "external":
        entries["xl/_rels/workbook.xml.rels"] = entries["xl/_rels/workbook.xml.rels"].replace(
            'Id="sheet"', 'Id="sheet" TargetMode="External"'
        )
    if mutation == "macro":
        entries["xl/vbaProject.bin"] = b"inert unreviewed bytes"
    if mutation == "duplicate_relation":
        key = "xl/_rels/workbook.xml.rels"
        entries[key] = entries[key].replace(
            "</Relationships>", entries[key].split(">", 1)[1].split("</Relationships>")[0] + "</Relationships>"
        )
    if mutation == "extra_sheet":
        entries["xl/worksheets/sheet2.xml"] = entries["xl/worksheets/sheet1.xml"]
    if mutation == "dimension":
        entries["xl/worksheets/sheet1.xml"] = entries["xl/worksheets/sheet1.xml"].replace(
            'ref="A1:C3"', 'ref="A1:XFD999999"'
        )
    with pytest.raises(ValueError):
        a.inspect_xlsx(xlsx(changes=entries))


def test_duplicate_zip_members_are_refused():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, value in parts().items():
            archive.writestr(name, value)
        with pytest.warns(UserWarning):
            archive.writestr("xl/workbook.xml", "duplicate")
    with pytest.raises(ValueError):
        a.inspect_xlsx(stream.getvalue())


def test_csv_never_silently_normalizes_changed_value_type_or_line_endings():
    expected = a.csv_bytes(VALUES)
    for changed in (
        expected.replace(b"120", b"121"),
        expected.replace(b"TRUE", b"1"),
        expected.replace(b"\r\n", b"\n"),
    ):
        with pytest.raises(ValueError):
            a.validate_export(changed, ".csv", VALUES)
