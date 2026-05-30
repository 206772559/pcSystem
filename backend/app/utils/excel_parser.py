"""Excel 导入解析：识别固定列 + 具体日期列 + 月度总需求列"""
import re
from io import BytesIO
from openpyxl import load_workbook

def parse_demand_excel(file_bytes: bytes) -> dict:
    wb = load_workbook(BytesIO(file_bytes), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"error": "Excel至少需要表头+1行数据"}

    headers = [str(h).strip() if h else "" for h in rows[0]]

    # 固定字段关键词映射
    fixed_keys = {
        "version": ["版本", "version"],
        "project_team": ["项目组", "project_team", "项目组别"],
        "customer": ["客户", "customer"],
        "project": ["项目", "project"],
        "model": ["型号", "model"],
        "customer_pn": ["客户pn", "customer_pn", "客户料号", "pn"],
    }

    col_map = {}
    date_cols = []

    for i, h in enumerate(headers):
        matched = False
        for key, aliases in fixed_keys.items():
            if h.lower() in [a.lower() for a in aliases]:
                col_map[key] = i
                matched = True
                break
        if not matched:
            # 判断列类型：具体日期(天维度) / 月份需求(月维度)
            if re.search(r'\d{4}[-/]\d{1,2}[-/]\d{1,2}', h):
                # 具体日期列: YYYY-M-D 或 YYYY-MM-DD → 天维度
                date_cols.append((i, h, "daily"))
            elif re.search(r'^\d{4}[-/]\d{1,2}$', h.strip()):
                # 纯月份列: YYYY-MM，仅年月无日 → 月维度
                date_cols.append((i, h, "monthly"))
            elif "月度总需求" in h or "月度需求" in h or h.endswith("月需求") or h.endswith("月总需求"):
                date_cols.append((i, h, "monthly"))
            elif re.search(r'\d{4}[-/]\d{1,2}', h) and "月" in h:
                date_cols.append((i, h, "monthly"))
            else:
                # 兜底：含日期关键词
                if any(kw in h for kw in ["需求", "日期", "月"]):
                    date_cols.append((i, h, "daily"))

    if not date_cols:
        return {"error": "未识别到日期列，请检查模板。表头应包含具体日期列(如2026-5-10)和月度总需求列"}

    # 解析数据行
    data = []
    for row in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        item = {}
        for key, ci in col_map.items():
            item[key] = str(row[ci]).strip() if ci < len(row) and row[ci] is not None else ""

        dynamic_dates = []
        for ci, hname, col_type in date_cols:
            val = row[ci] if ci < len(row) else None
            if val is not None and str(val).strip():
                try:
                    qty = int(float(str(val).strip()))
                except ValueError:
                    qty = 0
            else:
                qty = 0
            dynamic_dates.append({
                "date_label": hname,
                "quantity": qty,
                "type": col_type,
            })
        item["dynamic_dates"] = dynamic_dates
        data.append(item)

    return {"data": data, "date_cols": [h for _, h, _ in date_cols]}


def parse_material_excel(file_bytes: bytes) -> dict:
    """解析料号信息 Excel，返回料号列表"""
    wb = load_workbook(BytesIO(file_bytes), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"error": "Excel至少需要表头+1行数据"}

    headers = [str(h).strip() if h else "" for h in rows[0]]

    field_aliases = {
        "material_no": ["料号", "material_no"],
        "work_stage": ["工段", "work_stage", "工序"],
        "uph": ["UPH", "uph"],
        "line_no": ["线体", "line_no", "适用线体"],
        "labor_per_line": ["人力", "labor_per_line", "人力配置"],
        "bottleneck_hours": ["瓶颈工时", "bottleneck_hours"],
        "balance_rate": ["平衡率", "balance_rate"],
        "customer": ["客户", "customer"],
        "project": ["项目", "project"],
        "model": ["型号", "model"],
        "remark": ["备注", "remark"],
    }

    col_map = {}
    for i, h in enumerate(headers):
        for key, aliases in field_aliases.items():
            if h.lower() in [a.lower() for a in aliases]:
                col_map[key] = i
                break

    if "material_no" not in col_map:
        return {"error": "未找到'料号'列，请检查模板"}

    data = []
    for row in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        item = {}
        for key, ci in col_map.items():
            val = row[ci] if ci < len(row) and row[ci] is not None else ""
            item[key] = str(val).strip()
        if not item.get("material_no"):
            continue
        # 数值字段
        for fk in ["uph", "bottleneck_hours", "balance_rate", "labor_per_line"]:
            try:
                item[fk] = float(item.get(fk, 0))
            except (ValueError, TypeError):
                item[fk] = 0.0
        # 工段默认值
        if not item.get("work_stage"):
            item["work_stage"] = "SMT"
        # 字符串字段默认值
        for k in ["customer", "project", "model", "remark"]:
            if k not in item:
                item[k] = ""
        data.append(item)

    if not data:
        return {"error": "未解析到有效数据行"}

    return {"data": data}


def parse_pn_mapping_excel(file_bytes: bytes) -> dict:
    """解析 PN-成品对应关系 Excel（仅需客户PN和成品料号两列）"""
    wb = load_workbook(BytesIO(file_bytes), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"error": "Excel至少需要表头+1行数据"}

    headers = [str(h).strip() if h else "" for h in rows[0]]
    field_aliases = {
        "customer_pn": ["客户pn", "customer_pn", "客户料号", "pn"],
        "finish_material": ["成品料号", "finish_material", "内部成品料号", "料号"],
    }

    col_map = {}
    for i, h in enumerate(headers):
        for key, aliases in field_aliases.items():
            if h.lower() in [a.lower() for a in aliases]:
                col_map[key] = i
                break

    if "customer_pn" not in col_map or "finish_material" not in col_map:
        return {"error": "必须包含'客户PN'和'成品料号'两列"}

    data = []
    for row in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        item = {}
        for key, ci in col_map.items():
            val = row[ci] if ci < len(row) and row[ci] is not None else ""
            item[key] = str(val).strip()
        if not item.get("customer_pn") or not item.get("finish_material"):
            continue
        data.append(item)

    if not data:
        return {"error": "未解析到有效数据行"}

    return {"data": data}


def parse_bom_excel(file_bytes: bytes) -> dict:
    """解析 成品-子料 BOM Excel"""
    wb = load_workbook(BytesIO(file_bytes), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"error": "Excel至少需要表头+1行数据"}

    headers = [str(h).strip() if h else "" for h in rows[0]]
    field_aliases = {
        "finish_material": ["成品料号", "finish_material"],
        "sub_material": ["子料料号", "sub_material"],
        "usage_qty": ["用量", "usage_qty", "使用数量"],
        "unit": ["单位", "unit"],
    }

    col_map = {}
    for i, h in enumerate(headers):
        for key, aliases in field_aliases.items():
            if h.lower() in [a.lower() for a in aliases]:
                col_map[key] = i
                break

    if "finish_material" not in col_map or "sub_material" not in col_map:
        return {"error": "必须包含'成品料号'和'子料料号'两列"}

    data = []
    for row in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        item = {}
        for key, ci in col_map.items():
            val = row[ci] if ci < len(row) and row[ci] is not None else ""
            item[key] = str(val).strip()
        if not item.get("finish_material") or not item.get("sub_material"):
            continue
        try:
            item["usage_qty"] = int(float(item.get("usage_qty", 1)))
        except (ValueError, TypeError):
            item["usage_qty"] = 1
        item.setdefault("unit", "个")
        data.append(item)

    if not data:
        return {"error": "未解析到有效数据行"}

    return {"data": data}


def parse_line_excel(file_bytes: bytes) -> dict:
    """解析线体信息 Excel"""
    wb = load_workbook(BytesIO(file_bytes), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"error": "Excel至少需要表头+1行数据"}

    headers = [str(h).strip() if h else "" for h in rows[0]]
    field_aliases = {
        "line_name": ["线体名称", "line_name", "线体名"],
    }

    col_map = {}
    for i, h in enumerate(headers):
        for key, aliases in field_aliases.items():
            if h.lower() in [a.lower() for a in aliases]:
                col_map[key] = i
                break

    if "line_name" not in col_map:
        return {"error": "未找到'线体名称'列"}

    data = []
    for row in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        item = {}
        for key, ci in col_map.items():
            val = row[ci] if ci < len(row) and row[ci] is not None else ""
            item[key] = str(val).strip()
        if not item.get("line_name"):
            continue
        data.append(item)

    if not data:
        return {"error": "未解析到有效数据行"}

    return {"data": data}