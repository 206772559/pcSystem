from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import distinct
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.material import MaterialInfo, MaterialLineBody
from app.models.line import LineBody
from app.schemas import MaterialCreate, MaterialUpdate
from app.utils.excel_parser import parse_material_excel

router = APIRouter()


@router.get("/filters")
def get_filter_options(db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    q = db.query(MaterialInfo)
    return {
        "customers": sorted([r[0] for r in q.with_entities(distinct(MaterialInfo.customer)).all()]),
        "projects": sorted([r[0] for r in q.with_entities(distinct(MaterialInfo.project)).all()]),
        "models": sorted([r[0] for r in q.with_entities(distinct(MaterialInfo.model)).all()]),
    }


@router.get("/")
def list_materials(
    customer: str = "", project: str = "", model: str = "",
    keyword: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(MaterialInfo)
    if customer:
        ids = [x.strip() for x in customer.split(",") if x.strip()]
        if ids: query = query.filter(MaterialInfo.customer.in_(ids))
    if project:
        ids = [x.strip() for x in project.split(",") if x.strip()]
        if ids: query = query.filter(MaterialInfo.project.in_(ids))
    if model:
        ids = [x.strip() for x in model.split(",") if x.strip()]
        if ids: query = query.filter(MaterialInfo.model.in_(ids))
    if keyword:
        query = query.filter(
            MaterialInfo.material_no.like(f"%{keyword}%") |
            MaterialInfo.material_name.like(f"%{keyword}%")
        )
    total = query.count()
    items = query.order_by(MaterialInfo.id.desc()).offset((page - 1) * page_size).limit(page_size).all()

    result = []
    for m in items:
        mlbs = db.query(MaterialLineBody).filter(MaterialLineBody.material_id == m.id).all()
        result.append({
            "id": m.id, "material_no": m.material_no, "material_name": m.material_name,
            "work_stage": m.work_stage,
            "customer": m.customer, "project": m.project, "model": m.model, "remark": m.remark,
            "line_bodies": [
                {"line_body_id": lb.line_body_id, "labor_per_line": lb.labor_per_line,
                 "uph": lb.uph or 0,
                 "standard_hours": round(1 / lb.uph, 4) if lb.uph else 0,
                 "bottleneck_hours": lb.bottleneck_hours,
                 "balance_rate": lb.balance_rate}
                for lb in mlbs
            ],
            "created_at": m.created_at.isoformat() if m.created_at else None,
        })
    return {"items": result, "total": total, "page": page, "page_size": page_size}

@router.get("/suggest")
def suggest_materials(keyword: str = "", db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    query = db.query(MaterialInfo)
    if keyword:
        query = query.filter(MaterialInfo.material_no.like(f"%{keyword}%"))
    items = query.limit(20).all()
    return [{"material_no": m.material_no, "material_name": m.material_name, "customer": m.customer} for m in items]


@router.get("/by-no/{material_no}")
def get_material_by_no(material_no: str, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    m = db.query(MaterialInfo).filter(MaterialInfo.material_no == material_no).first()
    if not m:
        raise HTTPException(404, "料号不存在")
    return {"customer": m.customer or "", "project": m.project or "", "model": m.model or ""}


@router.post("/upload")
def upload_material_excel(file: UploadFile = File(...), db: Session = Depends(get_db),
                          current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    content = file.file.read()
    result = parse_material_excel(content)
    if result.get("error"):
        raise HTTPException(400, result["error"])

    created = 0
    updated = 0
    skipped = 0
    errors = []
    for item in result["data"]:
        material_no = item.get("material_no", "")
        if not material_no:
            skipped += 1
            continue

        try:
            uph = float(item.get("uph", 0))
        except ValueError:
            uph = 0.0
        bottleneck = item.get("bottleneck_hours") or None
        balance = item.get("balance_rate") or None

        existing = db.query(MaterialInfo).filter(MaterialInfo.material_no == material_no).first()
        if existing:
            existing.material_name = item.get("material_name", "") or existing.material_name
            existing.work_stage = item.get("work_stage", "SMT") or existing.work_stage
            existing.customer = item.get("customer", "") or existing.customer
            existing.project = item.get("project", "") or existing.project
            existing.model = item.get("model", "") or existing.model
            existing.remark = item.get("remark", "") or existing.remark
            m = existing
        else:
            m = MaterialInfo(
                material_no=material_no,
                material_name=item.get("material_name", ""),
                work_stage=item.get("work_stage", "SMT"),
                customer=item.get("customer", ""),
                project=item.get("project", ""),
                model=item.get("model", ""),
                remark=item.get("remark", ""),
            )
            db.add(m)
            db.flush()
            created += 1

        # 添加线体关联（料号+线体唯一，UPH等存储在线体级别）
        line_no = item.get("line_no", "")
        labor = int(item.get("labor_per_line", 0))
        if line_no:
            lb = db.query(LineBody).filter(
                (LineBody.line_no == line_no) | (LineBody.line_name == line_no)
            ).first()
            if lb:
                dup = db.query(MaterialLineBody).filter(
                    MaterialLineBody.material_id == m.id,
                    MaterialLineBody.line_body_id == lb.id,
                ).first()
                if dup:
                    dup.labor_per_line = labor or dup.labor_per_line
                    dup.uph = uph or dup.uph
                    dup.bottleneck_hours = bottleneck if bottleneck is not None else dup.bottleneck_hours
                    dup.balance_rate = balance if balance is not None else dup.balance_rate
                else:
                    db.add(MaterialLineBody(
                        material_id=m.id, line_body_id=lb.id, labor_per_line=labor or 1,
                        uph=uph, bottleneck_hours=bottleneck, balance_rate=balance,
                    ))
                    if existing:
                        updated += 1

    db.commit()
    return {
        "message": f"成功导入 {created} 条料号，新增线体关联 {updated} 条，跳过 {skipped} 条",
        "count": created,
        "updated": updated,
        "skipped": skipped,
        "errors": errors,
    }


@router.post("/")
def create_material(req: MaterialCreate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    if db.query(MaterialInfo).filter(MaterialInfo.material_no == req.material_no).first():
        raise HTTPException(400, "料号已存在")
    m = MaterialInfo(
        material_no=req.material_no, material_name=req.material_name,
        work_stage=req.work_stage,
        customer=req.customer, project=req.project, model=req.model, remark=req.remark,
    )
    db.add(m)
    db.flush()
    for lb in req.line_bodies:
        db.add(MaterialLineBody(
            material_id=m.id, line_body_id=lb.line_body_id, labor_per_line=lb.labor_per_line,
            uph=lb.uph, bottleneck_hours=lb.bottleneck_hours, balance_rate=lb.balance_rate,
        ))
    db.commit()
    return {"message": "创建成功", "id": m.id}

@router.put("/{material_id}")
def update_material(material_id: int, req: MaterialUpdate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    m = db.query(MaterialInfo).filter(MaterialInfo.id == material_id).first()
    if not m:
        raise HTTPException(404, "料号不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        if k != "line_bodies":
            setattr(m, k, v)
    if req.line_bodies is not None:
        db.query(MaterialLineBody).filter(MaterialLineBody.material_id == material_id).delete()
        for lb in req.line_bodies:
            db.add(MaterialLineBody(
                material_id=material_id, line_body_id=lb.line_body_id, labor_per_line=lb.labor_per_line,
                uph=lb.uph, bottleneck_hours=lb.bottleneck_hours, balance_rate=lb.balance_rate,
            ))
    db.commit()
    return {"message": "更新成功"}

@router.delete("/{material_id}")
def delete_material(material_id: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(MaterialLineBody).filter(MaterialLineBody.material_id == material_id).delete()
    db.query(MaterialInfo).filter(MaterialInfo.id == material_id).delete()
    db.commit()
    return {"message": "删除成功"}


@router.post("/batch-delete")
def batch_delete_materials(ids: list[int], db: Session = Depends(get_db),
                           current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    for mid in ids:
        db.query(MaterialLineBody).filter(MaterialLineBody.material_id == mid).delete()
    db.query(MaterialInfo).filter(MaterialInfo.id.in_(ids)).delete()
    db.commit()
    return {"message": f"成功删除 {len(ids)} 条"}
