from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import distinct
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.demand import DemandPlan
from app.models.pn_mapping import PnFinishMapping, FinishSubMapping
from app.models.material import MaterialInfo, MaterialLineBody
from app.models.line import LineBody
from app.schemas import DemandCreate
from app.utils.excel_parser import parse_demand_excel

router = APIRouter()


def _serialize(d):
    return {
        "id": d.id, "project_team": d.project_team, "customer": d.customer,
        "project": d.project, "model": d.model, "customer_pn": d.customer_pn,
        "version": d.version, "dynamic_dates": d.dynamic_dates or [],
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


@router.get("/filters")
def get_filter_options(db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    """返回所有可用的筛选选项（去重）"""
    q = db.query(DemandPlan)
    material_nos = sorted([r[0] for r in db.query(distinct(MaterialInfo.material_no)).filter(MaterialInfo.material_no != "").all()])
    work_stages = sorted([r[0] for r in db.query(distinct(MaterialInfo.work_stage)).filter(MaterialInfo.work_stage != "").all()])
    line_nos = sorted([r[0] for r in db.query(distinct(LineBody.line_no)).filter(LineBody.line_no != "").all()])
    return {
        "versions": sorted([r[0] for r in q.with_entities(distinct(DemandPlan.version)).filter(DemandPlan.version != "").all()], reverse=True),
        "customers": sorted([r[0] for r in q.with_entities(distinct(DemandPlan.customer)).filter(DemandPlan.customer != "").all()]),
        "project_teams": sorted([r[0] for r in q.with_entities(distinct(DemandPlan.project_team)).filter(DemandPlan.project_team != "").all()]),
        "projects": sorted([r[0] for r in q.with_entities(distinct(DemandPlan.project)).filter(DemandPlan.project != "").all()]),
        "models": sorted([r[0] for r in q.with_entities(distinct(DemandPlan.model)).filter(DemandPlan.model != "").all()]),
        "customer_pns": sorted([r[0] for r in q.with_entities(distinct(DemandPlan.customer_pn)).filter(DemandPlan.customer_pn != "").all()]),
        "material_nos": material_nos,
        "work_stages": work_stages,
        "line_nos": line_nos,
    }


def _format_lines(mat, mlb_by_mat, line_map):
    if not mat:
        return ""
    mlbs = mlb_by_mat.get(mat.id, [])
    # 按 UPPD=UPH/人力 降序
    mlbs_sorted = sorted(mlbs, key=lambda x: (x.uph or 0) / max(x.labor_per_line or 1, 1), reverse=True)
    parts = []
    for mlb in mlbs_sorted:
        ln = line_map.get(mlb.line_body_id)
        name = ln.line_name if ln else f"线体{mlb.line_body_id}"
        parts.append(f"{name}({mlb.labor_per_line}人|UPH:{mlb.uph or 0})")
    return ", ".join(parts)


@router.get("/summary")
def get_summary(
    version: str = Query(""),
    project_team: str = Query(""),
    customer: str = Query(""),
    project: str = Query(""),
    model: str = Query(""),
    customer_pn: str = Query(""),
    material_no: str = Query(""),
    work_stage: str = Query(""),
    line_no: str = Query(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """基础数据汇总：按需求版本展开 BOM，关联料号生产信息"""
    query = db.query(DemandPlan)
    if version:
        query = query.filter(DemandPlan.version == version)
    # 需求层面筛选
    if project_team:
        query = query.filter(DemandPlan.project_team.like(f"%{project_team}%"))
    if customer:
        query = query.filter(DemandPlan.customer.like(f"%{customer}%"))
    if project:
        query = query.filter(DemandPlan.project.like(f"%{project}%"))
    if model:
        query = query.filter(DemandPlan.model.like(f"%{model}%"))
    if customer_pn:
        query = query.filter(DemandPlan.customer_pn.like(f"%{customer_pn}%"))
    demands = query.order_by(DemandPlan.id).all()
    if not demands:
        return {"items": [], "total": 0}

    # 收集所有客户PN
    customer_pns = list({d.customer_pn for d in demands if d.customer_pn})

    # PN映射: customer_pn -> PnFinishMapping
    pn_map = {}
    if customer_pns:
        mappings = db.query(PnFinishMapping).filter(PnFinishMapping.customer_pn.in_(customer_pns)).all()
        for pm in mappings:
            if pm.customer_pn not in pn_map:
                pn_map[pm.customer_pn] = pm

    # 收集所有成品料号
    finish_mats = list({pm.finish_material for pm in pn_map.values()})

    # BOM: finish_material -> [FinishSubMapping]
    bom_by_finish = {}
    if finish_mats:
        boms = db.query(FinishSubMapping).filter(FinishSubMapping.finish_material.in_(finish_mats)).all()
        for b in boms:
            bom_by_finish.setdefault(b.finish_material, []).append(b)

    # 收集所有料号（成品+子料）
    all_nos = set(finish_mats)
    for blist in bom_by_finish.values():
        for b in blist:
            all_nos.add(b.sub_material)

    # 料号信息: material_no -> MaterialInfo
    mat_map = {}
    if all_nos:
        mats = db.query(MaterialInfo).filter(MaterialInfo.material_no.in_(list(all_nos))).all()
        if material_no:
            mats = [m for m in mats if material_no in m.material_no]
        if work_stage:
            mats = [m for m in mats if work_stage in (m.work_stage or "")]
        mat_map = {m.material_no: m for m in mats}

    # 线体关联: material_id -> [MaterialLineBody]
    mlb_by_mat = {}
    line_map = {}
    if mat_map:
        mat_ids = [m.id for m in mat_map.values()]
        mlbs = db.query(MaterialLineBody).filter(MaterialLineBody.material_id.in_(mat_ids)).all()
        for mlb in mlbs:
            mlb_by_mat.setdefault(mlb.material_id, []).append(mlb)
        line_ids = list({mlb.line_body_id for mlb in mlbs})
        if line_ids:
            lines = db.query(LineBody).filter(LineBody.id.in_(line_ids)).all()
            line_map = {l.id: l for l in lines}

    # 构建结果：每行一个料号，成品在前，子料按工段排序在后
    # 工段排序权重
    _stage_order = {"包装": 0, "组装": 1, "测试": 2, "SMT": 3}

    def _make_row(d, mat, lines):
        return {
            "project_team": d.project_team, "customer": d.customer,
            "project": d.project, "model": d.model, "customer_pn": d.customer_pn,
            "material_no": mat.material_no if mat else "",
            "work_stage": mat.work_stage if mat else "",
            "lines": lines,
        }

    result = []
    for d in demands:
        pm = pn_map.get(d.customer_pn)
        if not pm:
            continue

        fm = pm.finish_material
        fmat = mat_map.get(fm)
        f_lines = _format_lines(fmat, mlb_by_mat, line_map)

        sub_list = bom_by_finish.get(fm, [])
        # 子料按工段排序，只保留在 mat_map 中的子料
        sub_list_sorted = sorted(
            [s for s in sub_list if s.sub_material in mat_map],
            key=lambda s: _stage_order.get(
                (mat_map.get(s.sub_material).work_stage if mat_map.get(s.sub_material) else ""), 99))

        # 第一行：成品料号（成品料在mat_map中时才输出）
        if fm in mat_map:
            result.append(_make_row(d, fmat, f_lines))

        # 后续行：子料
        for sub in sub_list_sorted:
            smat = mat_map.get(sub.sub_material)
            s_lines = _format_lines(smat, mlb_by_mat, line_map)
            result.append(_make_row(d, smat, s_lines))

    # 线体筛选（后置过滤）
    if line_no:
        result = [r for r in result if line_no in (r.get("lines") or "")]

    return {"items": result, "total": len(result)}


@router.get("/")
def list_demands(
    version: str = "",
    customer: str = "",
    project_team: str = "",
    project: str = "",
    model: str = "",
    customer_pn: str = "",
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(DemandPlan)
    for field, val in [("version", version), ("customer", customer),
                       ("project_team", project_team), ("project", project),
                       ("model", model), ("customer_pn", customer_pn)]:
        if val:
            ids = [x.strip() for x in val.split(",") if x.strip()]
            if ids:
                col = getattr(DemandPlan, field)
                query = query.filter(col.in_(ids))
    total = query.count()
    items = query.order_by(DemandPlan.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [_serialize(d) for d in items],
        "total": total, "page": page, "page_size": page_size,
    }


@router.post("/")
def create_demand(req: DemandCreate, db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    d = DemandPlan(
        project_team=req.project_team, customer=req.customer,
        project=req.project, model=req.model, customer_pn=req.customer_pn,
        version=req.version, dynamic_dates=req.dynamic_dates,
    )
    db.add(d)
    db.commit()
    return {"message": "创建成功", "id": d.id}


@router.post("/upload")
def upload_demand_excel(file: UploadFile = File(...), db: Session = Depends(get_db),
                        current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    content = file.file.read()
    result = parse_demand_excel(content)
    if result.get("error"):
        raise HTTPException(400, result["error"])

    default_version = datetime.now().strftime("%Y%m%d-%H%M%S")
    created = 0
    for item in result["data"]:
        d = DemandPlan(
            project_team=item.get("project_team", ""),
            customer=item.get("customer", ""),
            project=item.get("project", ""),
            model=item.get("model", ""),
            customer_pn=item.get("customer_pn", ""),
            version=item.get("version") or default_version,
            dynamic_dates=item.get("dynamic_dates", []),
        )
        db.add(d)
        created += 1
    db.commit()
    return {"message": f"成功导入 {created} 条需求", "count": created,
            "version": default_version, "date_cols": result.get("date_cols", [])}


@router.delete("/{demand_id}")
def delete_demand(demand_id: int, db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(DemandPlan).filter(DemandPlan.id == demand_id).delete()
    db.commit()
    return {"message": "删除成功"}


@router.post("/batch-delete")
def batch_delete(ids: list[int], db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(DemandPlan).filter(DemandPlan.id.in_(ids)).delete()
    db.commit()
    return {"message": f"成功删除 {len(ids)} 条需求"}
