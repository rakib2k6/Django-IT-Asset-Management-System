import csv
import io
from datetime import date, datetime
from decimal import Decimal
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FORMULA_PREFIXES = ("=", "+", "-", "@")
DEFAULT_EXPORT_MAX_ROWS = 5000
EXCEL_MAX_SHEET_NAME = 31
EXCEL_HEADER_ROW_IDX = 4
EXCEL_HEADER_ROW_HEIGHT = 24
EXCEL_MIN_COL_WIDTH = 12
EXCEL_MAX_COL_WIDTH = 42
EXCEL_COL_PADDING = 4
BRAND_PRIMARY_HEX = "17283F"
BRAND_META_HEX = "5A687A"
BRAND_BORDER_HEX = "D8E0E8"
PDF_META_HEX = "#526174"
PDF_TEXT_HEX = "#26364b"
PDF_GRID_HEX = "#d6dee6"
PDF_ALT_ROW_HEX = "#f7f9fb"
PDF_FOOTER_HEX = "#6c757d"


def sanitize_spreadsheet_value(value):
    """Neutralize spreadsheet formula injection for untrusted string cells."""
    if not isinstance(value, str):
        return value
    stripped = value.lstrip()
    if value.startswith(("\t", "\r")) or (stripped and stripped[0] in FORMULA_PREFIXES):
        return f"'{value}"
    return value


def _format_csv_cell(value):
    if value is None or value == "":
        return ""
    if isinstance(value, datetime):
        return timezone.localtime(value).strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    return sanitize_spreadsheet_value(str(value))


def _format_pdf_cell(value):
    if value is None or value == "":
        return "—"
    if isinstance(value, datetime):
        return timezone.localtime(value).strftime("%d %b %Y")
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    if isinstance(value, Decimal):
        return f"{value:,.2f}"
    return str(value)


def _timestamp_slug():
    return timezone.localtime().strftime("%Y%m%d_%H%M%S")


def export_csv_response(title, filename_prefix, headers, rows, filter_summary=None):
    """Stream filtered report rows as a UTF-8 CSV download."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="{filename_prefix}_{_timestamp_slug()}.csv"'
    )
    response.write("\ufeff")

    writer = csv.writer(response)
    writer.writerow([sanitize_spreadsheet_value(h) for h in headers])
    for row in rows:
        writer.writerow([_format_csv_cell(cell) for cell in row])
    return response


def export_excel_response(
    title,
    filename_prefix,
    headers,
    rows,
    filter_summary=None,
    sheet_name="Report",
):
    """Generate a styled XLSX workbook for filtered report rows."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:EXCEL_MAX_SHEET_NAME]

    header_fill = PatternFill(start_color=BRAND_PRIMARY_HEX, end_color=BRAND_PRIMARY_HEX, fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    title_font = Font(bold=True, color=BRAND_PRIMARY_HEX, size=14)
    meta_font = Font(color=BRAND_META_HEX, size=10)
    thin_side = Side(style="thin", color=BRAND_BORDER_HEX)
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    generated_str = timezone.localtime().strftime("%d %b %Y %I:%M %p")
    filter_text = " | ".join(filter_summary) if filter_summary else "None (All records)"

    ws.append([title])
    ws["A1"].font = title_font
    ws.append([f"Generated: {generated_str}   |   Filters: {filter_text}"])
    ws["A2"].font = meta_font
    ws.append([])

    header_row_idx = EXCEL_HEADER_ROW_IDX
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row_idx, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = cell_border
    ws.row_dimensions[header_row_idx].height = EXCEL_HEADER_ROW_HEIGHT

    col_widths = [len(str(h)) for h in headers]

    if rows:
        for row_offset, row in enumerate(rows, start=header_row_idx + 1):
            for col_idx, raw_val in enumerate(row, start=1):
                cell = ws.cell(row=row_offset, column=col_idx)
                if isinstance(raw_val, datetime):
                    val = timezone.localtime(raw_val).date()
                    cell.value = val
                    cell.number_format = "yyyy-mm-dd"
                    display_len = 12
                elif isinstance(raw_val, date):
                    cell.value = raw_val
                    cell.number_format = "yyyy-mm-dd"
                    display_len = 12
                elif isinstance(raw_val, Decimal):
                    cell.value = float(raw_val)
                    cell.number_format = "#,##0.00"
                    display_len = len(f"{raw_val:,.2f}")
                elif raw_val is None:
                    cell.value = ""
                    display_len = 2
                else:
                    sanitized = sanitize_spreadsheet_value(str(raw_val))
                    cell.value = sanitized
                    display_len = len(sanitized)

                cell.border = cell_border
                cell.alignment = Alignment(vertical="center")
                if display_len > col_widths[col_idx - 1]:
                    col_widths[col_idx - 1] = display_len
    else:
        empty_row_idx = header_row_idx + 1
        ws.cell(row=empty_row_idx, column=1, value="No matching records found.")
        ws.cell(row=empty_row_idx, column=1).font = meta_font

    ws.freeze_panes = f"A{header_row_idx + 1}"

    for col_idx, width in enumerate(col_widths, start=1):
        col_letter = get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = min(
            max(width + EXCEL_COL_PADDING, EXCEL_MIN_COL_WIDTH), EXCEL_MAX_COL_WIDTH
        )

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="{filename_prefix}_{_timestamp_slug()}.xlsx"'
    )
    return response


def export_pdf_response(
    title,
    filename_prefix,
    headers,
    rows,
    filter_summary=None,
    col_widths=None,
    use_landscape=True,
):
    """Generate a multi-page ReportLab PDF with repeating headers and metadata."""
    buffer = io.BytesIO()
    pagesize = landscape(A4) if use_landscape else A4

    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor(f"#{BRAND_PRIMARY_HEX}"),
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "ReportMeta",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor(PDF_META_HEX),
        spaceAfter=2,
    )
    header_cell_style = ParagraphStyle(
        "TableHeaderCell",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.white,
        leading=11,
    )
    body_cell_style = ParagraphStyle(
        "TableBodyCell",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.HexColor(PDF_TEXT_HEX),
        leading=10.5,
    )

    generated_str = timezone.localtime().strftime("%d %b %Y %I:%M %p")
    filter_text = " | ".join(filter_summary) if filter_summary else "None (All records)"

    elements = [
        Paragraph(escape(title), title_style),
        Paragraph(f"<b>Generated:</b> {escape(generated_str)}", meta_style),
        Paragraph(f"<b>Active Filters:</b> {escape(filter_text)}", meta_style),
        Paragraph(f"<b>Total Records:</b> {len(rows)}", meta_style),
        Spacer(1, 8),
    ]

    table_data = [
        [Paragraph(escape(str(h)), header_cell_style) for h in headers]
    ]

    if rows:
        for row in rows:
            table_data.append(
                [Paragraph(escape(_format_pdf_cell(cell)), body_cell_style) for cell in row]
            )
    else:
        empty_row = [Paragraph("No matching records found.", body_cell_style)] + [
            Paragraph("", body_cell_style) for _ in range(len(headers) - 1)
        ]
        table_data.append(empty_row)

    available_width = doc.width
    if col_widths and len(col_widths) == len(headers):
        total_weight = sum(col_widths)
        computed_widths = [available_width * (w / total_weight) for w in col_widths]
    else:
        computed_widths = [available_width / len(headers)] * len(headers)

    table = Table(table_data, colWidths=computed_widths, repeatRows=1)
    table_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(f"#{BRAND_PRIMARY_HEX}")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(PDF_GRID_HEX)),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(PDF_ALT_ROW_HEX)]),
    ]
    if not rows:
        table_style.append(("SPAN", (0, 1), (-1, 1)))
        table_style.append(("ALIGN", (0, 1), (-1, 1), "CENTER"))
    table.setStyle(TableStyle(table_style))
    elements.append(table)

    def _draw_page_number(canvas_obj, document):
        canvas_obj.saveState()
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.setFillColor(colors.HexColor(PDF_FOOTER_HEX))
        canvas_obj.drawRightString(
            document.pagesize[0] - document.rightMargin,
            9 * mm,
            f"ITAMS Report | Page {document.page}",
        )
        canvas_obj.restoreState()

    doc.build(elements, onFirstPage=_draw_page_number, onLaterPages=_draw_page_number)

    buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="{filename_prefix}_{_timestamp_slug()}.pdf"'
    )
    return response


def build_export_response(
    export_format,
    title,
    filename_prefix,
    headers,
    rows,
    filter_summary=None,
    sheet_name="Report",
    pdf_col_widths=None,
):
    """Dispatch CSV, Excel, or PDF export response consistently with safety row cap."""
    max_rows = getattr(settings, "REPORT_EXPORT_MAX_ROWS", DEFAULT_EXPORT_MAX_ROWS)
    rows_list = list(rows)
    truncated = False
    if max_rows and len(rows_list) > max_rows:
        rows_list = rows_list[:max_rows]
        truncated = True
        filter_summary = list(filter_summary or [])
        filter_summary.append(
            f"Truncated to first {max_rows} rows (refine filters for full data)"
        )

    if export_format == "csv":
        response = export_csv_response(title, filename_prefix, headers, rows_list, filter_summary)
    elif export_format == "excel":
        response = export_excel_response(
            title,
            filename_prefix,
            headers,
            rows_list,
            filter_summary=filter_summary,
            sheet_name=sheet_name,
        )
    elif export_format == "pdf":
        response = export_pdf_response(
            title,
            filename_prefix,
            headers,
            rows_list,
            filter_summary=filter_summary,
            col_widths=pdf_col_widths,
            use_landscape=True,
        )
    else:
        raise ValueError(f"Unsupported export format: {export_format}")

    if truncated:
        response["X-ITAMS-Export-Truncated"] = "true"
    return response
