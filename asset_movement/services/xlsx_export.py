from __future__ import annotations

from datetime import datetime, date
from html import escape
from io import BytesIO
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile


def _col_name(index: int) -> str:
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _cell(ref: str, value: Any, style: int = 0) -> str:
    if value is None:
        value = ""
    if isinstance(value, bool):
        text = "TRUE" if value else "FALSE"
    elif isinstance(value, (datetime, date)):
        text = value.isoformat()
    else:
        text = str(value)
    text = escape(text)
    return f'<c r="{ref}" t="inlineStr" s="{style}"><is><t xml:space="preserve">{text}</t></is></c>'


def _row_xml(row_number: int, values: list[Any], style: int = 0) -> str:
    cells = []
    for index, value in enumerate(values, start=1):
        ref = f"{_col_name(index)}{row_number}"
        cells.append(_cell(ref, value, style=style))
    return f'<row r="{row_number}">{"".join(cells)}</row>'


def build_report_xlsx_bytes(metadata: dict[str, Any], rows: list[dict[str, Any]]) -> bytes:
    headers = [
        "Asset Tag",
        "Asset Name",
        "Asset Barcode",
        "User Name",
        "User Barcode",
        "Action",
        "Checked Out At",
        "Checked In At",
        "Duration",
        "Operator",
        "Status",
    ]
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>
""",
        )
        zf.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>
""",
        )
        zf.writestr(
            "docProps/core.xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
    xmlns:dc="http://purl.org/dc/elements/1.1/"
    xmlns:dcterms="http://purl.org/dc/terms/"
    xmlns:dcmitype="http://purl.org/dc/dcmitype/"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:creator>Asset Movement Console</dc:creator>
  <cp:lastModifiedBy>Asset Movement Console</cp:lastModifiedBy>
  <dc:title>Asset Movement Report</dc:title>
  <dc:description>Exported movement report</dc:description>
</cp:coreProperties>
""",
        )
        zf.writestr(
            "docProps/app.xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
    xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Asset Movement Console</Application>
</Properties>
""",
        )
        zf.writestr(
            "xl/workbook.xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="Report" sheetId="1" r:id="rId1"/>
  </sheets>
</workbook>
""",
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>
""",
        )
        zf.writestr(
            "xl/styles.xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="2">
    <font>
      <sz val="11"/>
      <color theme="1"/>
      <name val="Calibri"/>
      <family val="2"/>
    </font>
    <font>
      <b/>
      <sz val="11"/>
      <color rgb="FFFFFFFF"/>
      <name val="Calibri"/>
      <family val="2"/>
    </font>
  </fonts>
  <fills count="2">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
  </fills>
  <borders count="1">
    <border>
      <left/>
      <right/>
      <top/>
      <bottom/>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="2">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
  </cellXfs>
</styleSheet>
""",
        )

        title = "Asset Movement Report"
        generated_at = metadata.get("generated_at", "")
        filters = metadata.get("filters", {})
        summary = metadata.get("summary", {})
        sheet_rows = []
        sheet_rows.append(_row_xml(1, [title], style=1))
        sheet_rows.append(_row_xml(2, ["Generated at", generated_at]))
        sheet_rows.append(_row_xml(3, ["Date range", filters.get("date_range", "-")]))
        sheet_rows.append(_row_xml(4, ["Action", filters.get("action", "-")]))
        sheet_rows.append(_row_xml(5, ["Search", filters.get("search", "-")]))
        sheet_rows.append(_row_xml(7, ["Summary"], style=1))
        sheet_rows.append(_row_xml(8, ["Total records", summary.get("total_records", 0)]))
        sheet_rows.append(_row_xml(9, ["Open records", summary.get("open_records", 0)]))
        sheet_rows.append(_row_xml(10, ["Assets outside now", summary.get("open_count", 0)]))
        sheet_rows.append(_row_xml(11, []))
        sheet_rows.append(_row_xml(12, headers, style=1))

        for row_number, row in enumerate(rows, start=13):
            sheet_rows.append(
                _row_xml(
                    row_number,
                    [
                        row.get("asset_tag", ""),
                        row.get("asset_name", ""),
                        row.get("asset_barcode", ""),
                        row.get("user_name", ""),
                        row.get("user_barcode", ""),
                        row.get("action", ""),
                        row.get("checked_out_at", ""),
                        row.get("checked_in_at", ""),
                        row.get("duration", ""),
                        row.get("operator_name", ""),
                        row.get("status", ""),
                    ],
                )
            )

        max_row = 12 + len(rows)
        auto_filter_ref = f"A12:K{max_row}"
        sheet_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <dimension ref="A1:K{max_row}"/>
  <sheetViews>
    <sheetView workbookViewId="0">
      <pane ySplit="12" topLeftCell="A13" activePane="bottomLeft" state="frozen"/>
    </sheetView>
  </sheetViews>
  <sheetFormatPr defaultRowHeight="18"/>
  <cols>
    <col min="1" max="1" width="18" customWidth="1"/>
    <col min="2" max="2" width="28" customWidth="1"/>
    <col min="3" max="3" width="18" customWidth="1"/>
    <col min="4" max="4" width="24" customWidth="1"/>
    <col min="5" max="5" width="18" customWidth="1"/>
    <col min="6" max="6" width="14" customWidth="1"/>
    <col min="7" max="8" width="20" customWidth="1"/>
    <col min="9" max="9" width="14" customWidth="1"/>
    <col min="10" max="10" width="18" customWidth="1"/>
    <col min="11" max="11" width="14" customWidth="1"/>
  </cols>
  <sheetData>
    {rows}
  </sheetData>
  <autoFilter ref="{auto_filter_ref}"/>
</worksheet>
""".format(rows="".join(sheet_rows), max_row=max_row, auto_filter_ref=auto_filter_ref)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)

    return output.getvalue()
