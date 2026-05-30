"""Excel 导出生成"""
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side

def export_schedule_excel(results: list) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "排产结果"

    headers = [
        "客户PN", "料号", "线体", "UPH", "人力",
        "排产日期", "需求数量", "已排数量", "未排数量",
        "所需工时(h)", "排产天数版本", "线体信息版本", "备注"
    ]
    header_font = Font(bold=True, size=11)
    header_align = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )

    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.alignment = header_align
        cell.border = thin_border

    for row_idx, r in enumerate(results, 2):
        values = [
            r.get("customer_pn", ""),
            r.get("material_no", ""),
            r.get("line", ""),
            r.get("uph", 0), r.get("labor", 1),
            r.get("schedule_date", ""),
            r.get("require_qty", 0), r.get("scheduled_qty", 0),
            r.get("unscheduled_qty", 0), r.get("need_hours", 0),
            r.get("pd_version", ""), r.get("tlc_version", ""),
            r.get("remark", ""),
        ]
        for col, v in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col, value=v)
            cell.border = thin_border

    # 自适应列宽
    for col in range(1, len(headers) + 1):
        max_len = len(str(ws.cell(row=1, column=col).value or ""))
        for row in range(1, len(results) + 2):
            val = str(ws.cell(row=row, column=col).value or "")
            max_len = max(max_len, len(val))
        ws.column_dimensions[ws.cell(row=1, column=col).column_letter].width = min(max_len + 4, 30)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output.getvalue()
