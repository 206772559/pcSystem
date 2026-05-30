from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import distinct
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.material import MaterialInfo
from app.models.pn_mapping import PnFinishMapping
from app.schemas import PnMappingCreate, PnMappingUpdate
from app.utils.excel_parser import parse_pn_mapping_excel

router = APIRouter()


@router.get("/filters")
def get_filter_options(db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    q = db.query(PnFinishMapping)
    return {
        "customer_pns": sorted([r[0] for r in q.with_entities(distinct(PnFinishMapping.customer_pn)).all()]),
        "finish_materials": sorted([r[0] for r in q.with_entities(distinct(PnFinishMapping.finish_material)).all()]),
        "customers": sorted([r[0] for r in q.with_entities(distinct(PnFinishMapping.customer)).all()]),
        "models": sorted([r[0] for r in q.with_entities(distinct(PnFinishMapping.model)).all()]),
        "projects": sorted([r[0] for r in q.with_entities(distinct(PnFinishMapping.project)).filter(PnFinishMapping.project != "").all()]),
    }


@router.get("/")
def list_mappings(
    customer_pn: str = "",
    finish_material: str = "",
    customer: str = "",
    model: str = "",
    project: str = "",
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(PnFinishMapping)
    if customer_pn:
        ids = [x.strip() for x in customer_pn.split(",") if x.strip()]
        if ids: query = query.filter(PnFinishMapping.customer_pn.in_(ids))
    if finish_material:
        ids = [x.strip() for x in finish_material.split(",") if x.strip()]
        if ids: query = query.filter(PnFinishMapping.finish_material.in_(ids))
    if customer:
        ids = [x.strip() for x in customer.split(",") if x.strip()]
        if ids: query = query.filter(PnFinishMapping.customer.in_(ids))
    if model:
        ids = [x.strip() for x in model.split(",") if x.strip()]
        if ids: query = query.filter(PnFinishMapping.model.in_(ids))
    if project:
        ids = [x.strip() for x in project.split(",") if x.strip()]
        if ids: query = query.filter(PnFinishMapping.project.in_(ids))
    total = query.count()
    items = query.order_by(PnFinishMapping.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [
            {"id": m.id, "customer_pn": m.customer_pn, "finish_material": m.finish_material,
             "customer": m.customer, "model": m.model, "project": m.project or "",
             "status": m.status,
             "created_at": m.created_at.isoformat() if m.created_at else None}
            for m in items
        ],
        "total": total, "page": page, "page_size": page_size,
    }

@router.post("/upload")
def upload_pn_mapping_excel(file: UploadFile = File(...), db: Session = Depends(get_db),
                            current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    content = file.file.read()
    result = parse_pn_mapping_excel(content)
    if result.get("error"):
        raise HTTPException(400, result["error"])

    created = 0
    skipped = 0
    errors = []
    for item in result["data"]:
        cp = item.get("customer_pn", "").strip()
        fm = item.get("finish_material", "").strip()
        if not cp or not fm:
            skipped += 1
            continue
        existing = db.query(PnFinishMapping).filter(
            PnFinishMapping.customer_pn == cp,
            PnFinishMapping.finish_material == fm,
        ).first()
        if existing:
            errors.append(f"客户PN {cp} → {fm} 已存在，跳过")
            skipped += 1
            continue
        # 从料号信息自动带出客户、项目、型号
        mat = db.query(MaterialInfo).filter(MaterialInfo.material_no == fm).first()
        m = PnFinishMapping(
            customer_pn=cp,
            finish_material=fm,
            customer=mat.customer if mat else "",
            model=mat.model if mat else "",
            project=mat.project if mat else "",
            status=1,
        )
        db.add(m)
        created += 1
    db.commit()
    return {
        "message": f"成功导入 {created} 条，跳过 {skipped} 条",
        "count": created, "skipped": skipped, "errors": errors,
    }


@router.post("/")
def create_mapping(req: PnMappingCreate, db: Session = Depends(get_db),
                   current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    existing = db.query(PnFinishMapping).filter(
        PnFinishMapping.customer_pn == req.customer_pn,
        PnFinishMapping.status == 1,
    ).first()
    if existing:
        raise HTTPException(400, "该客户PN已绑定成品料号，不可重复绑定")
    # 从料号信息自动带出客户、项目、型号（如前端未传）
    customer = req.customer
    project = req.project
    model = req.model
    if req.finish_material and (not customer or not model):
        mat = db.query(MaterialInfo).filter(MaterialInfo.material_no == req.finish_material).first()
        if mat:
            customer = customer or mat.customer or ""
            model = model or mat.model or ""
            project = project or mat.project or ""
    m = PnFinishMapping(
        customer_pn=req.customer_pn,
        finish_material=req.finish_material,
        customer=customer,
        model=model,
        project=project,
        status=1,
    )
    db.add(m)
    db.commit()
    return {"message": "创建成功", "id": m.id}

@router.put("/{mapping_id}")
def update_mapping(mapping_id: int, req: PnMappingUpdate, db: Session = Depends(get_db),
                   current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    m = db.query(PnFinishMapping).filter(PnFinishMapping.id == mapping_id).first()
    if not m:
        raise HTTPException(404, "映射不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(m, k, v)
    db.commit()
    return {"message": "更新成功"}

@router.delete("/{mapping_id}")
def delete_mapping(mapping_id: int, db: Session = Depends(get_db),
                   current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(PnFinishMapping).filter(PnFinishMapping.id == mapping_id).delete()
    db.commit()
    return {"message": "删除成功"}


@router.post("/batch-delete")
def batch_delete(ids: list[int], db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(PnFinishMapping).filter(PnFinishMapping.id.in_(ids)).delete()
    db.commit()
    return {"message": f"成功删除 {len(ids)} 条"}
