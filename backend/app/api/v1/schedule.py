from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from collections import defaultdict
from io import BytesIO
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.schedule_result import ScheduleResult
from app.models.material import MaterialInfo
from app.models.demand import DemandPlan
from app.models.pn_mapping import PnFinishMapping
from app.schemas import ScheduleRunRequest
from app.services.scheduling import run_schedule
from app.services.excel_service import export_schedule_excel

router = APIRouter()

WORK_STAGE_ORDER = {"包装": 0, "组装": 1, "SMT": 2}


@router.post("/run")
def trigger_schedule(req: ScheduleRunRequest, db: Session = Depends(get_db),
                     current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    if not req.version:
        raise HTTPException(400, "请选择需求版本")
    task_id, results = run_schedule(db, req.version)
    if not results:
        return {"message": "排产完成但无结果", "warning": "请检查排产天数版本是否已配置或该版本是否有需求", "task_id": task_id, "results": []}
    return {"message": "排产完成", "task_id": task_id, "count": len(results), "results": results[:200]}


@router.get("/results")
def get_results(
    task_id: str = "", customer_pn: str = "", line_no: str = "", material_no: str = "",
    page: int = Query(1, ge=1), page_size: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """排产—需求：按(客户PN, 料号)汇总到月维度"""
    query = db.query(ScheduleResult)
    if task_id:
        query = query.filter(ScheduleResult.task_id == task_id)
    if customer_pn:
        query = query.filter(ScheduleResult.customer_pn.like(f"%{customer_pn}%"))
    if line_no:
        query = query.filter(
            (ScheduleResult.finish_line == line_no) | (ScheduleResult.sub_line == line_no)
        )
    if material_no:
        query = query.filter(
            (ScheduleResult.finish_material == material_no) | (ScheduleResult.sub_material == material_no)
        )
    items = query.order_by(ScheduleResult.id).all()

    # 加载 work_stage 映射
    material_stages = {}
    for m in db.query(MaterialInfo).all():
        material_stages[m.material_no] = m.work_stage or ""

    # 按(客户PN, 料号, 月份, 线体)汇总
    agg = {}
    agg_order = []
    for r in items:
        material_no = r.finish_material or r.sub_material
        month = r.schedule_date[:7] if r.schedule_date and len(r.schedule_date) >= 7 else ""
        line_no = r.finish_line or r.sub_line
        key = (r.customer_pn, material_no, month, line_no)
        if key not in agg:
            agg[key] = {
                "customer_pn": r.customer_pn,
                "material_no": material_no,
                "line": line_no,
                "uph": r.uph or 0,
                "labor": r.labor or 1,
                "schedule_date": month,
                "require_qty": r.require_qty,
                "scheduled_qty": 0,
                "unscheduled_qty": 0,
                "need_hours": 0,
                "line_initial_hours": r.line_initial_hours or 0,
                "line_remaining_hours": r.line_remaining_hours or 0,
                "work_stage": material_stages.get(material_no, ""),
            }
            agg_order.append(key)
        entry = agg[key]
        entry["scheduled_qty"] += r.scheduled_qty or 0
        entry["unscheduled_qty"] += r.unscheduled_qty or 0
        entry["need_hours"] += r.need_hours or 0
        if (r.scheduled_qty or 0) > 0:
            entry["uph"] = r.uph or entry["uph"]
            entry["labor"] = r.labor or entry["labor"]
            entry["line_initial_hours"] = r.line_initial_hours or entry["line_initial_hours"]
        entry["line_remaining_hours"] = r.line_remaining_hours or entry["line_remaining_hours"]
    for k in agg:
        agg[k]["need_hours"] = round(agg[k]["need_hours"], 2)

    # 排序：日期 → 客户PN → work_stage → 已排优先 → 料号 → 线体
    result_items = []
    for key in agg_order:
        entry = agg[key]
        entry["id"] = 0
        entry["task_id"] = task_id
        entry["demand_version"] = ""
        result_items.append(entry)

    result_items.sort(key=lambda e: (
        e["schedule_date"],
        e["customer_pn"],
        WORK_STAGE_ORDER.get(e.get("work_stage", ""), 99),
        0 if e["scheduled_qty"] > 0 else 1,
        e["material_no"],
        e["line"],
    ))
    for e in result_items:
        e.pop("work_stage", None)

    total = len(result_items)
    start = (page - 1) * page_size
    end = start + page_size
    return {
        "items": result_items[start:end],
        "total": total, "page": page, "page_size": page_size,
    }


@router.get("/results/by-line")
def get_results_by_line(
    task_id: str = Query(...), line_no: str = "", material_no: str = "",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """排产—线体：按月+线体维度展示，与排产—需求数据一致，线体剩余时间倒序"""
    query = db.query(ScheduleResult).filter(ScheduleResult.task_id == task_id)
    if line_no:
        query = query.filter(
            (ScheduleResult.finish_line == line_no) | (ScheduleResult.sub_line == line_no)
        )
    if material_no:
        query = query.filter(
            (ScheduleResult.finish_material == material_no) | (ScheduleResult.sub_material == material_no)
        )
    items = query.order_by(ScheduleResult.id).all()

    if not items:
        return {"items": [], "total": 0}

    material_stages = {}
    for m in db.query(MaterialInfo).all():
        material_stages[m.material_no] = m.work_stage or ""

    # 按(客户PN, 料号, 月份, 线体)汇总 —— 排产—线体维度需区分线体
    agg = {}
    agg_order = []
    for r in items:
        material_no = r.finish_material or r.sub_material
        month = r.schedule_date[:7] if r.schedule_date and len(r.schedule_date) >= 7 else ""
        line_no = r.finish_line or r.sub_line
        key = (r.customer_pn, material_no, month, line_no)
        if key not in agg:
            agg[key] = {
                "customer_pn": r.customer_pn,
                "material_no": material_no,
                "line": line_no,
                "uph": r.uph or 0,
                "labor": r.labor or 1,
                "schedule_date": month,
                "require_qty": r.require_qty,
                "scheduled_qty": 0,
                "unscheduled_qty": 0,
                "need_hours": 0,
                "line_initial_hours": r.line_initial_hours or 0,
                "line_remaining_hours": r.line_remaining_hours or 0,
                "work_stage": material_stages.get(material_no, ""),
            }
            agg_order.append(key)
        entry = agg[key]
        entry["scheduled_qty"] += r.scheduled_qty or 0
        entry["unscheduled_qty"] += r.unscheduled_qty or 0
        entry["need_hours"] += r.need_hours or 0
        if (r.scheduled_qty or 0) > 0:
            entry["uph"] = r.uph or entry["uph"]
            entry["labor"] = r.labor or entry["labor"]
            entry["line_initial_hours"] = r.line_initial_hours or entry["line_initial_hours"]
        entry["line_remaining_hours"] = r.line_remaining_hours or entry["line_remaining_hours"]
    for k in agg:
        agg[k]["need_hours"] = round(agg[k]["need_hours"], 2)

    # 排序：日期 → 线体 → 已排优先 → 线体剩余时间倒序
    result_items = [agg[k] for k in agg_order]
    for e in result_items:
        e.pop("work_stage", None)
    result_items.sort(key=lambda e: (
        e["schedule_date"],
        e["line"],
        0 if e["scheduled_qty"] > 0 else 1,
        -(e["line_remaining_hours"] or 0),
    ))

    return {"items": result_items, "total": len(result_items)}


@router.get("/results/summary")
def get_results_summary(
    task_id: str = Query(...),
    customer_pn: str = Query(""),
    material_no: str = Query(""),
    line_no: str = Query(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """排产—结果汇总：按月维度，需求数量+所排线体+所排数量+所需时间"""
    query = db.query(ScheduleResult).filter(ScheduleResult.task_id == task_id)
    if customer_pn:
        query = query.filter(ScheduleResult.customer_pn.like(f"%{customer_pn}%"))
    if material_no:
        query = query.filter(
            (ScheduleResult.finish_material == material_no) | (ScheduleResult.sub_material == material_no)
        )
    if line_no:
        query = query.filter(
            (ScheduleResult.finish_line == line_no) | (ScheduleResult.sub_line == line_no)
        )
    results = query.order_by(ScheduleResult.id).all()
    if not results:
        return {"months": [], "items": []}

    demand_version = results[0].demand_version
    demands = db.query(DemandPlan).filter(DemandPlan.version == demand_version).all()
    demand_map = {d.customer_pn: d for d in demands}

    # 按(客户PN, 料号, 月份, 线体)汇总
    agg = {}
    agg_order = []
    all_months = set()
    for r in results:
        mat = r.finish_material or r.sub_material
        month = r.schedule_date[:7] if r.schedule_date and len(r.schedule_date) >= 7 else ""
        if not month:
            continue
        ln = r.finish_line or r.sub_line
        key = (r.customer_pn, mat, month, ln)
        if key not in agg:
            agg[key] = {
                "customer_pn": r.customer_pn,
                "material_no": mat,
                "line": ln,
                "demand_qty": r.require_qty or 0,
                "scheduled_qty": 0,
                "unscheduled_qty": 0,
                "need_hours": 0,
            }
            agg_order.append(key)
        entry = agg[key]
        entry["demand_qty"] = max(entry["demand_qty"], r.require_qty or 0)
        entry["scheduled_qty"] += r.scheduled_qty or 0
        entry["unscheduled_qty"] += r.unscheduled_qty or 0
        entry["need_hours"] += r.need_hours or 0
        all_months.add(month)

    for k in agg:
        agg[k]["need_hours"] = round(agg[k]["need_hours"], 2)

    # 按(客户PN, 料号, 线体)归组，每月数据放入 months 列表
    row_map = {}
    row_order = []
    for key in agg_order:
        cpn, mat, month, ln = key
        row_key = (cpn, mat, ln)
        entry = agg[key]
        if row_key not in row_map:
            dm = demand_map.get(cpn)
            row_map[row_key] = {
                "project_team": dm.project_team if dm else "",
                "customer": dm.customer if dm else "",
                "project": dm.project if dm else "",
                "model": dm.model if dm else "",
                "customer_pn": cpn,
                "material_no": mat,
                "line": ln,
                "month_data": {},
            }
            row_order.append(row_key)
        row_map[row_key]["month_data"][month] = {
            "demand_qty": entry["demand_qty"],
            "scheduled_qty": entry["scheduled_qty"],
            "unscheduled_qty": entry["unscheduled_qty"],
            "need_hours": entry["need_hours"],
        }

    # 过滤掉所有月份都无排产数据的行
    items = []
    for k in row_order:
        row = row_map[k]
        has_data = any(v["scheduled_qty"] > 0 or v["unscheduled_qty"] > 0 for v in row["month_data"].values())
        if has_data:
            items.append(row)
    items.sort(key=lambda x: (x["customer_pn"], x["material_no"], x["line"]))

    return {"months": sorted(all_months), "items": items}


@router.get("/results/export")
def export_results(
    task_id: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = db.query(ScheduleResult).filter(ScheduleResult.task_id == task_id).all()
    if not items:
        raise HTTPException(404, "无排产结果")
    data = [
        {"customer_pn": r.customer_pn,
         "material_no": r.finish_material or r.sub_material,
         "line": r.finish_line or r.sub_line,
         "uph": r.uph or 0, "labor": r.labor or 1,
         "schedule_date": r.schedule_date,
         "require_qty": r.require_qty, "scheduled_qty": r.scheduled_qty,
         "unscheduled_qty": r.unscheduled_qty, "need_hours": r.need_hours,
         "pd_version": r.pd_version, "tlc_version": r.tlc_version, "remark": r.remark}
        for r in items
    ]
    excel_bytes = export_schedule_excel(data)
    return StreamingResponse(
        BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=schedule_{task_id}.xlsx"}
    )


@router.get("/tasks")
def list_tasks(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tasks = db.query(ScheduleResult.task_id, ScheduleResult.created_at).distinct().order_by(
        ScheduleResult.created_at.desc()
    ).limit(20).all()
    return [{"task_id": t[0], "created_at": t[1].isoformat() if t[1] else None} for t in tasks]
