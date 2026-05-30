from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import distinct
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.pn_mapping import FinishSubMapping
from app.models.material import MaterialInfo
from app.schemas import BomCreate, BomUpdate
from app.utils.excel_parser import parse_bom_excel

router = APIRouter()


@router.get("/filters")
def get_filter_options(db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    q = db.query(FinishSubMapping)
    return {
        "finish_materials": sorted([r[0] for r in q.with_entities(distinct(FinishSubMapping.finish_material)).all()]),
        "sub_materials": sorted([r[0] for r in q.with_entities(distinct(FinishSubMapping.sub_material)).all()]),
    }


@router.get("/")
def list_bom(
    finish_material: str = "",
    sub_material: str = "",
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(FinishSubMapping)
    if finish_material:
        ids = [x.strip() for x in finish_material.split(",") if x.strip()]
        if ids: query = query.filter(FinishSubMapping.finish_material.in_(ids))
    if sub_material:
        ids = [x.strip() for x in sub_material.split(",") if x.strip()]
        if ids: query = query.filter(FinishSubMapping.sub_material.in_(ids))
    total = query.count()
    items = query.order_by(FinishSubMapping.id.desc()).offset((page - 1) * page_size).limit(page_size).all()

    # 批量查询子料工段
    sub_nos = list({i.sub_material for i in items})
    stage_map = {}
    if sub_nos:
        mats = db.query(MaterialInfo).filter(MaterialInfo.material_no.in_(sub_nos)).all()
        stage_map = {m.material_no: m.work_stage for m in mats}

    return {
        "items": [
            {"id": i.id, "finish_material": i.finish_material, "sub_material": i.sub_material,
             "sub_work_stage": stage_map.get(i.sub_material, ""),
             "usage_qty": i.usage_qty, "unit": i.unit, "status": i.status,
             "created_at": i.created_at.isoformat() if i.created_at else None}
            for i in items
        ],
        "total": total, "page": page, "page_size": page_size,
    }

@router.get("/by-finish/{finish_material}")
def get_by_finish(finish_material: str, db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_user)):
    items = db.query(FinishSubMapping).filter(FinishSubMapping.finish_material == finish_material).all()
    return [
        {"id": i.id, "finish_material": i.finish_material, "sub_material": i.sub_material,
         "usage_qty": i.usage_qty, "unit": i.unit, "status": i.status}
        for i in items
    ]

@router.post("/upload")
def upload_bom_excel(file: UploadFile = File(...), db: Session = Depends(get_db),
                     current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    content = file.file.read()
    result = parse_bom_excel(content)
    if result.get("error"):
        raise HTTPException(400, result["error"])

    created = 0
    skipped = 0
    errors = []
    for item in result["data"]:
        fm = item.get("finish_material", "").strip()
        sm = item.get("sub_material", "").strip()
        if not fm or not sm:
            skipped += 1
            continue
        existing = db.query(FinishSubMapping).filter(
            FinishSubMapping.finish_material == fm,
            FinishSubMapping.sub_material == sm,
        ).first()
        if existing:
            errors.append(f"BOM {fm} → {sm} 已存在，跳过")
            skipped += 1
            continue
        b = FinishSubMapping(
            finish_material=fm,
            sub_material=sm,
            usage_qty=item.get("usage_qty", 1),
            unit=item.get("unit", "个"),
            status=1,
        )
        db.add(b)
        created += 1
    db.commit()
    return {
        "message": f"成功导入 {created} 条，跳过 {skipped} 条",
        "count": created, "skipped": skipped, "errors": errors,
    }


@router.post("/")
def create_bom(req: BomCreate, db: Session = Depends(get_db),
               current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    b = FinishSubMapping(**req.model_dump())
    db.add(b)
    db.commit()
    return {"message": "创建成功", "id": b.id}

@router.put("/{bom_id}")
def update_bom(bom_id: int, req: BomUpdate, db: Session = Depends(get_db),
               current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    b = db.query(FinishSubMapping).filter(FinishSubMapping.id == bom_id).first()
    if not b:
        raise HTTPException(404, "BOM记录不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(b, k, v)
    db.commit()
    return {"message": "更新成功"}

@router.delete("/{bom_id}")
def delete_bom(bom_id: int, db: Session = Depends(get_db),
               current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(FinishSubMapping).filter(FinishSubMapping.id == bom_id).delete()
    db.commit()
    return {"message": "删除成功"}


@router.post("/batch-delete")
def batch_delete(ids: list[int], db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(FinishSubMapping).filter(FinishSubMapping.id.in_(ids)).delete()
    db.commit()
    return {"message": f"成功删除 {len(ids)} 条"}
