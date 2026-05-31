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
from app.models.production_day import ProductionDay, TrialLineChange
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


@router.get("/loading")
def get_loading(
    task_id: str = Query(...),
    line_no: str = Query(""),
    version: str = Query(""),
    project_team: str = Query(""),
    customer: str = Query(""),
    project: str = Query(""),
    model: str = Query(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Loading 计算：需求loading(已分配/未分配) + 保养loading + 换线loading + 试产loading"""
    # 排产结果
    q = db.query(ScheduleResult).filter(ScheduleResult.task_id == task_id)
    if line_no:
        q = q.filter((ScheduleResult.finish_line == line_no) | (ScheduleResult.sub_line == line_no))
    results = q.order_by(ScheduleResult.id).all()
    if not results:
        return {"months": [], "items": [], "total_loading": {}}

    demand_version = results[0].demand_version
    demands = db.query(DemandPlan).filter(DemandPlan.version == demand_version).all()
    demand_map = {d.customer_pn: d for d in demands}

    # 排产天数 (按月份查)
    pd_list = db.query(ProductionDay).filter(ProductionDay.version_status == 1).all()
    pd_by_month = {}
    for pd in pd_list:
        mkey = f"{pd.year}/{pd.month:02d}"
        pd_by_month[mkey] = pd

    # 试产换线 (按线体+月份查)
    tlc_list = db.query(TrialLineChange).filter(TrialLineChange.version_status == 1).all()
    tlc_by_line_month = {}
    for t in tlc_list:
        tlc_by_line_month[(t.line_no, t.plan_month)] = t

    # 汇总: key = (version, project_team, line, project, model, uph, month)
    agg = {}
    agg_order = []
    all_months = set()

    for r in results:
        mat = r.finish_material or r.sub_material
        ln = r.finish_line or r.sub_line
        month = r.schedule_date[:7] if r.schedule_date and len(r.schedule_date) >= 7 else ""
        if not month or not ln:
            continue
        dm = demand_map.get(r.customer_pn)
        if not dm:
            continue
        uph_val = r.uph or 0
        if uph_val <= 0:
            continue

        key = (dm.version, dm.project_team or "", ln, dm.project or "", dm.model or "", uph_val, month)
        if key not in agg:
            agg[key] = {
                "version": dm.version,
                "project_team": dm.project_team or "",
                "customer": dm.customer or "",
                "line": ln,
                "project": dm.project or "",
                "model": dm.model or "",
                "uph": uph_val,
                "scheduled_qty": 0,
                "unscheduled_qty": 0,
            }
            agg_order.append(key)
        agg[key]["scheduled_qty"] += r.scheduled_qty or 0
        agg[key]["unscheduled_qty"] += r.unscheduled_qty or 0
        all_months.add(month)

    # 计算 loading (仅需求 loading)
    row_map = {}
    row_order = []
    # demand_rows 按 (version, project_team, line) 记录该线体最后一条 demand 行的索引
    line_last_demand = {}

    for key in agg_order:
        ver, pt, ln, proj, mdl, uph, month = key
        entry = agg[key]
        row_key = (pt, ln, proj, mdl, uph)

        mp = month.replace("/", "-")[:7]
        pd = pd_by_month.get(month) or pd_by_month.get(mp)
        if not pd:
            for k, v in pd_by_month.items():
                if k.replace("-", "/") == month or k == mp:
                    pd = v
                    break
        if not pd:
            continue

        available_days = pd.available_days or 1
        work_hours = pd.work_hours or 8
        eff = pd.efficiency_discount or 1.0

        sched_load = (entry["scheduled_qty"] / uph) / work_hours / eff / available_days if uph > 0 else 0
        unsched_load = (entry["unscheduled_qty"] / uph) / work_hours / eff / available_days if uph > 0 else 0

        if row_key not in row_map:
            row_map[row_key] = {
                "version": ver,
                "project_team": pt,
                "customer": entry.get("customer", ""),
                "line": ln,
                "project": proj,
                "model": mdl,
                "uph": uph,
                "row_type": "demand",
                "month_data": {},
            }
            row_order.append(row_key)

        row_map[row_key]["month_data"][month] = {
            "demand_scheduled_loading": round(sched_load, 4),
            "demand_unscheduled_loading": round(unsched_load, 4),
            "total_loading": round(sched_load + unsched_load, 4),
        }

    # 收集每 (version, project_team, line) 组合，为每个组合的所有月份生成 overhead 行
    line_ver_pt = {}  # key=(ver, pt, ln) -> {version, project_team, line}
    for key in agg_order:
        ver, pt, ln = key[0], key[1], key[2]
        line_ver_pt[(ver, pt, ln)] = (ver, pt, ln)

    # 收集所有月份的 pd 和 tlc lookup
    # 为 overhead 行准备：对每条线，遍历所有月份
    months_for_overhead = sorted(all_months)
    overhead_map = {}
    for (ver, pt, ln) in line_ver_pt.values():
        for month in months_for_overhead:
            m_std = month.replace("/", "-")[:7]
            pd = pd_by_month.get(month) or pd_by_month.get(m_std)
            if not pd:
                for k, v in pd_by_month.items():
                    if k.replace("-", "/") == month or k == m_std:
                        pd = v
                        break
            if not pd:
                continue
            available_days = pd.available_days or 1
            work_hours = pd.work_hours or 8
            eff = pd.efficiency_discount or 1.0

            tlc = tlc_by_line_month.get((ln, m_std))
            maint = (tlc.maintenance_time or 0) if tlc else 0
            chg = ((tlc.change_times or 0) * (tlc.change_time_per or 0)) if tlc else 0
            trial = ((tlc.trial_qty or 0) * (tlc.trial_time_per or 0)) if tlc else 0

            maint_load = maint / work_hours / eff if work_hours > 0 and eff > 0 else 0
            chg_load = chg / work_hours / eff if work_hours > 0 and eff > 0 else 0
            trial_load = trial / available_days / work_hours / eff if available_days > 0 and work_hours > 0 and eff > 0 else 0

            for label, field, load_val in [("保养", "maint", round(maint_load, 4)), ("换线", "chg", round(chg_load, 4)), ("试产", "trial", round(trial_load, 4))]:
                okey = (ver, pt, ln, label)
                if okey not in overhead_map:
                    overhead_map[okey] = {
                        "version": ver,
                        "project_team": pt,
                        "customer": "",
                        "line": ln,
                        "project": label,
                        "model": "",
                        "uph": 0,
                        "row_type": field,
                        "month_data": {},
                    }
                overhead_map[okey]["month_data"][month] = {
                    "demand_scheduled_loading": load_val,
                    "demand_unscheduled_loading": 0,
                    "total_loading": load_val,
                }

    # 过滤掉所有月份 total_loading 都为 0 的 overhead 行
    filtered_overhead = []
    for ov in overhead_map.values():
        if any(m.get("total_loading", 0) > 0 for m in ov["month_data"].values()):
            filtered_overhead.append(ov)

    # 合并 demand + overhead 行，按 (project_team, line, is_demand, overhead_order, project, model) 排序
    overhead_order = {"保养": 0, "换线": 1, "试产": 2}
    items = [row_map[k] for k in row_order] + filtered_overhead
    items.sort(key=lambda x: (
        x["project_team"],
        x["line"],
        0 if x.get("row_type") == "demand" else 1,
        "" if x.get("row_type") == "demand" else str(overhead_order.get(x["project"], 99)),
        x["project"] if x.get("row_type") == "demand" else "",
        x["model"],
    ))

    # 为每条线体添加汇总行：汇总该线体所有 demand + overhead loading
    line_groups = {}
    for it in items:
        lk = (it["version"], it["project_team"], it["line"])
        if lk not in line_groups:
            line_groups[lk] = []
        line_groups[lk].append(it)

    summary_rows = []
    for lk, group in line_groups.items():
        ver, pt, ln = lk
        month_totals = {}
        for m in all_months:
            total = 0
            for it in group:
                md = it.get("month_data", {}).get(m, {})
                total += md.get("demand_scheduled_loading", 0) + md.get("demand_unscheduled_loading", 0)
            month_totals[m] = round(total, 4)
        summary_rows.append({
            "version": ver,
            "project_team": pt,
            "customer": "",
            "line": ln,
            "project": f"{ln}线体loading汇总",
            "model": "",
            "uph": 0,
            "row_type": "line_summary",
            "month_data": {
                m: {
                    "demand_scheduled_loading": v,
                    "demand_unscheduled_loading": 0,
                    "total_loading": v,
                }
                for m, v in month_totals.items()
            },
            "_lk": lk,
        })

    # 将汇总行插入到对应线体的最后一行之后
    for sr in summary_rows:
        lk = sr.pop("_lk")
        # 找到该线体组的最后位置
        insert_at = len(items) - 1
        for i in range(len(items) - 1, -1, -1):
            if items[i]["version"] == lk[0] and items[i]["project_team"] == lk[1] and items[i]["line"] == lk[2]:
                insert_at = i + 1
                break
        items.insert(insert_at, sr)

    # 应用筛选
    if version:
        items = [it for it in items if it.get("version") == version]
    if project_team:
        items = [it for it in items if project_team in (it.get("project_team") or "")]
    if customer:
        items = [it for it in items if customer in (it.get("customer") or "")]
    if project:
        items = [it for it in items if project in (it.get("project") or "")]
    if model:
        items = [it for it in items if model in (it.get("model") or "")]

    months_sorted = sorted(all_months)
    return {"months": months_sorted, "items": items}


@router.get("/tasks")
def list_tasks(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tasks = db.query(ScheduleResult.task_id, ScheduleResult.created_at).distinct().order_by(
        ScheduleResult.created_at.desc()
    ).limit(20).all()
    return [{"task_id": t[0], "created_at": t[1].isoformat() if t[1] else None} for t in tasks]


@router.get("/loading/demand-detail")
def get_loading_demand_detail(
    task_id: str = Query(...),
    line_no: str = Query(...),
    project: str = Query(""),
    model: str = Query(""),
    uph: float = Query(0),
    month: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Loading 需求明细：查看该 line+project+model+month 下每条排产记录"""
    q = db.query(ScheduleResult).filter(
        ScheduleResult.task_id == task_id,
        (ScheduleResult.finish_line == line_no) | (ScheduleResult.sub_line == line_no),
    )
    # 按月份筛选 schedule_date
    results = q.order_by(ScheduleResult.id).all()
    items = []
    for r in results:
        m = r.schedule_date[:7] if r.schedule_date and len(r.schedule_date) >= 7 else ""
        if m != month:
            continue
        if project and r.customer_pn:
            # 通过 DemandPlan 获取 project/model
            pass
        items.append({
            "customer_pn": r.customer_pn,
            "material_no": r.finish_material or r.sub_material,
            "schedule_date": r.schedule_date,
            "require_qty": r.require_qty,
            "scheduled_qty": r.scheduled_qty,
            "unscheduled_qty": r.unscheduled_qty,
            "need_hours": round(r.need_hours or 0, 2),
            "uph": r.uph or 0,
            "line": r.finish_line or r.sub_line,
        })
    # 按 project/model 过滤
    demand_version = results[0].demand_version if results else ""
    demands = db.query(DemandPlan).filter(DemandPlan.version == demand_version).all()
    dm_map = {d.customer_pn: d for d in demands}
    filtered = []
    for it in items:
        dm = dm_map.get(it["customer_pn"])
        if dm:
            if project and dm.project != project:
                continue
            if model and dm.model != model:
                continue
            if uph > 0 and abs((it["uph"] or 0) - uph) > 0.01:
                continue
            it["project"] = dm.project
            it["model"] = dm.model
        filtered.append(it)
    return {"items": filtered}


@router.get("/loading/overhead-detail")
def get_loading_overhead_detail(
    line_no: str = Query(...),
    month: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Loading 开销明细：查看该线体+月份的换线/试产/保养原始数据"""
    m_std = month.replace("/", "-")[:7]
    tlc = db.query(TrialLineChange).filter(
        TrialLineChange.line_no == line_no,
        TrialLineChange.plan_month == m_std,
        TrialLineChange.version_status == 1,
    ).first()
    if not tlc:
        return {
            "line_no": line_no,
            "plan_month": month,
            "maintenance_time": 0,
            "change_times": 0,
            "change_time_per": 0,
            "trial_qty": 0,
            "trial_time_per": 0,
        }
    return {
        "line_no": tlc.line_no,
        "plan_month": tlc.plan_month,
        "maintenance_time": tlc.maintenance_time or 0,
        "change_times": tlc.change_times or 0,
        "change_time_per": tlc.change_time_per or 0,
        "trial_qty": tlc.trial_qty or 0,
        "trial_time_per": tlc.trial_time_per or 0,
    }
