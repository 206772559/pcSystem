"""核心排产算法"""
import uuid
from collections import defaultdict
from sqlalchemy.orm import Session
from app.models.material import MaterialInfo, MaterialLineBody
from app.models.pn_mapping import PnFinishMapping, FinishSubMapping
from app.models.production_day import ProductionDay, TrialLineChange
from app.models.line import LineBody
from app.models.demand import DemandPlan
from app.models.schedule_result import ScheduleResult

# 线体显示顺序：包装 → 组装 → SMT
WORK_STAGE_ORDER = {"包装": 0, "组装": 1, "SMT": 2}


def run_schedule(db: Session, version: str) -> tuple[str, list]:
    task_id = uuid.uuid4().hex[:12]

    # 1. 加载线体映射
    line_id_to_no = {lb.id: lb.line_no for lb in db.query(LineBody).all()}

    # 2. 加载需求
    demands = db.query(DemandPlan).filter(DemandPlan.version == version).order_by(DemandPlan.id).all()
    if not demands:
        return task_id, []

    # 3. 加载物料 + 线体数据
    all_materials = {}
    for m in db.query(MaterialInfo).all():
        mlbs = db.query(MaterialLineBody).filter(MaterialLineBody.material_id == m.id).all()
        all_materials[m.material_no] = {"info": m, "line_bodies": mlbs}

    # 4. 加载 PN 映射
    pn_map = {}
    for pm in db.query(PnFinishMapping).filter(PnFinishMapping.status == 1).all():
        pn_map[pm.customer_pn] = pm

    # 5. 加载 BOM
    bom_map = defaultdict(list)
    for b in db.query(FinishSubMapping).filter(FinishSubMapping.status == 1).all():
        bom_map[b.finish_material].append(b)

    # 6. 找出所有需求中涉及的月份
    all_months = set()
    for demand in demands:
        for dd_entry in (demand.dynamic_dates or []):
            dl = dd_entry.get("date_label", "")
            if dl and len(dl) >= 7:
                all_months.add(dl[:7])  # "2026/05"

    if not all_months:
        return task_id, []

    all_results = []

    for month_prefix in sorted(all_months):
        # 7. 该月份的排产天数
        year = int(month_prefix[:4])
        month_num = int(month_prefix[5:7])
        schedule_month_str = month_prefix.replace("/", "-")
        pd_query = db.query(ProductionDay).filter(
            ProductionDay.version_status == 1,
            ProductionDay.year == year,
            ProductionDay.month == month_num,
        )
        production_days = pd_query.all()
        if not production_days:
            continue
        pd_global = production_days[0]
        total_available_days = pd_global.available_days
        daily_work_hours = pd_global.work_hours
        pd_version = pd_global.version

        # 8. 该月份的线体信息
        tlc_list = db.query(TrialLineChange).filter(
            TrialLineChange.plan_month == schedule_month_str,
        ).all()
        line_overhead = {}
        tlc_map = {}
        for t in tlc_list:
            tlc_map[t.line_no] = t
            trial_time = (t.trial_qty or 0) * (t.trial_time_per or 0)
            change_time = (t.change_times or 0) * (t.change_time_per or 0)
            total_overhead = (t.maintenance_time or 0) + trial_time + change_time
            line_overhead[t.line_no] = total_overhead / total_available_days if total_available_days else 0
        has_tlc = len(tlc_list) > 0

        # 9. 计算每条线的初始可用时长（整月）
        line_initial = {}
        for t in tlc_list:
            overhead = line_overhead.get(t.line_no, 0)
            line_initial[t.line_no] = round(max(daily_work_hours - overhead, 0) * total_available_days, 2)

        # 10. 每天每线的可用产能
        daily_cap = {}

        # 10. 按月份汇总该月需求
        single_line_items = []
        multi_line_items = []

        for demand in demands:
            pn_mapping = pn_map.get(demand.customer_pn)
            if not pn_mapping:
                continue
            finish_material = pn_mapping.finish_material
            sub_materials = bom_map.get(finish_material, [])

            total_qty = 0
            for dd_entry in (demand.dynamic_dates or []):
                date_label = dd_entry.get("date_label", "")
                if date_label and date_label[:7] == month_prefix:
                    total_qty += dd_entry.get("quantity", 0)

            if total_qty <= 0:
                continue

            _classify(finish_material, demand.customer_pn, total_qty, month_prefix, True,
                      all_materials, line_id_to_no, single_line_items, multi_line_items)
            for sub in sub_materials:
                sub_qty = total_qty * sub.usage_qty
                _classify(sub.sub_material, demand.customer_pn, sub_qty, month_prefix, False,
                          all_materials, line_id_to_no, single_line_items, multi_line_items)

        # 11. 排序
        multi_line_items.sort(key=lambda x: x["uppd"], reverse=True)
        ordered_items = single_line_items + multi_line_items

        # 12. 排产
        raw_results = []

        for item in ordered_items:
            require_qty = item["require_qty"]
            candidate_lines = item["candidate_lines"]
            if not candidate_lines:
                continue

            remaining = require_qty
            for line_no, uph, labor, uppd in candidate_lines:
                if remaining <= 0:
                    break
                for day in range(1, total_available_days + 1):
                    if remaining <= 0:
                        break

                    key = (line_no, day)
                    if key not in daily_cap:
                        overhead = line_overhead.get(line_no, 0)
                        net_hours = max(daily_work_hours - overhead, 0)
                        daily_cap[key] = {"total": net_hours, "used": 0}

                    cap = daily_cap[key]
                    available_hours = cap["total"] - cap["used"]
                    if available_hours <= 0:
                        continue

                    max_qty = int(available_hours * uph) if uph else 0
                    if max_qty <= 0:
                        continue

                    schedule_qty = min(remaining, max_qty)
                    hours_used = schedule_qty / uph if uph else 0
                    cap["used"] += hours_used

                    raw_results.append({
                        **item,
                        "line": line_no,
                        "uph": uph,
                        "labor": labor,
                        "schedule_date": f"{month_prefix}/D{day}",
                        "scheduled_qty": schedule_qty,
                        "unscheduled_qty": 0,
                        "need_hours": round(hours_used, 2),
                    })
                    remaining -= schedule_qty

            if remaining > 0:
                best_line, best_uph, best_labor, _ = candidate_lines[0]
                raw_results.append({
                    **item,
                    "line": best_line,
                    "uph": best_uph,
                    "labor": best_labor,
                    "schedule_date": month_prefix,
                    "scheduled_qty": 0,
                    "unscheduled_qty": remaining,
                    "need_hours": 0,
                })

        # 13. 计算每条线每天的剩余时间
        line_day_remaining = {}
        line_total_remaining = {}
        for (line_no, day), cap in daily_cap.items():
            remaining_hours = round(cap["total"] - cap["used"], 2)
            line_day_remaining[(line_no, f"{month_prefix}/D{day}")] = remaining_hours
            line_total_remaining[line_no] = line_total_remaining.get(line_no, 0) + remaining_hours

        # 14. 构建该月结果并存储
        for r in raw_results:
            tlc_ver = (tlc_map[r["line"]].version or "") if r["line"] in tlc_map else ""
            rem_key = (r["line"], r["schedule_date"])
            line_rem = line_day_remaining.get(rem_key)
            if line_rem is None:
                # 未排产行：使用该线体当月总剩余时间
                line_rem = round(line_total_remaining.get(r["line"], 0), 2)
            line_init = line_initial.get(r["line"], round(daily_work_hours * total_available_days, 2))

            sr = ScheduleResult(
                task_id=task_id, demand_version=version, customer_pn=r["customer_pn"],
                finish_material=r["material_no"], sub_material="",
                finish_line=r["line"], sub_line="",
                schedule_date=r["schedule_date"], require_qty=r["require_qty"],
                scheduled_qty=r["scheduled_qty"], unscheduled_qty=r["unscheduled_qty"],
                need_hours=r["need_hours"], uph=r.get("uph", 0), labor=r.get("labor", 1),
                line_remaining_hours=line_rem, line_initial_hours=line_init,
                pd_version=pd_version, tlc_version=tlc_ver,
                remark="" if has_tlc else "无试产换线数据",
            )
            db.add(sr)

            all_results.append({
                "customer_pn": r["customer_pn"],
                "material_no": r["material_no"],
                "line": r["line"],
                "uph": r.get("uph", 0),
                "labor": r.get("labor", 1),
                "schedule_date": r["schedule_date"],
                "require_qty": r["require_qty"],
                "scheduled_qty": r["scheduled_qty"],
                "unscheduled_qty": r["unscheduled_qty"],
                "need_hours": r["need_hours"],
                "line_remaining_hours": line_rem,
                "line_initial_hours": line_init,
                "pd_version": pd_version,
                "tlc_version": tlc_ver,
                "is_finish": r.get("is_finish", True),
                "work_stage": r.get("work_stage", ""),
                "remark": "" if has_tlc else "无试产换线数据",
            })

    db.commit()
    return task_id, all_results


def _classify(material_no, customer_pn, require_qty, date_label, is_finish,
              all_materials, line_id_to_no, single_list, multi_list):
    mat_data = all_materials.get(material_no)
    if not mat_data:
        return

    candidate_lines = []
    for lb in mat_data["line_bodies"]:
        line_no = line_id_to_no.get(lb.line_body_id)
        if line_no:
            uph = lb.uph or 0
            labor = lb.labor_per_line or 1
            uppd = uph / labor
            candidate_lines.append((line_no, uph, labor, round(uppd, 4)))

    if not candidate_lines:
        return

    candidate_lines.sort(key=lambda x: -x[3])

    item = {
        "customer_pn": customer_pn,
        "material_no": material_no,
        "is_finish": is_finish,
        "date_label": date_label,
        "require_qty": require_qty,
        "candidate_lines": candidate_lines,
        "uppd": candidate_lines[0][3],
        "work_stage": mat_data["info"].work_stage or "",
    }

    if len(candidate_lines) == 1:
        single_list.append(item)
    else:
        multi_list.append(item)
