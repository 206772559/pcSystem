from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.production_day import ProductionDay, ProductionDayArchive
from app.schemas import ProductionDayCreate
from app.services.version import generate_version, archive_version

router = APIRouter()


def _serialize(i):
    return {
        "id": i.id, "year": i.year, "month": i.month,
        "available_days": i.available_days, "work_hours": i.work_hours,
        "efficiency_discount": getattr(i, "efficiency_discount", 1.0),
        "version": i.version, "version_status": i.version_status,
        "creator": i.creator, "remark": i.remark,
        "created_at": i.created_at.isoformat() if i.created_at else None,
    }


@router.get("/")
def list_production_days(
    year: int = 0, month: int = 0, version_status: int | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(ProductionDay)
    if year:
        query = query.filter(ProductionDay.year == year)
    if month:
        query = query.filter(ProductionDay.month == month)
    if version_status is not None:
        query = query.filter(ProductionDay.version_status == version_status)
    total = query.count()
    items = query.order_by(ProductionDay.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [_serialize(i) for i in items], "total": total, "page": page, "page_size": page_size}


@router.get("/archives")
def list_archives(
    year: int = 0, month: int = 0,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(ProductionDayArchive)
    if year:
        query = query.filter(ProductionDayArchive.year == year)
    if month:
        query = query.filter(ProductionDayArchive.month == month)
    total = query.count()
    items = query.order_by(ProductionDayArchive.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [_serialize(i) for i in items], "total": total, "page": page, "page_size": page_size}


@router.post("/")
def create_production_day(req: ProductionDayCreate, db: Session = Depends(get_db),
                          current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    version = generate_version("PD")
    pd = ProductionDay(
        year=req.year, month=req.month,
        available_days=req.available_days, work_hours=req.work_hours,
        efficiency_discount=req.efficiency_discount,
        version=version, version_status=1, creator=current_user.real_name,
        remark=req.remark,
    )
    db.add(pd)
    db.commit()
    return {"message": "创建成功", "version": version, "id": pd.id}


@router.post("/{pd_id}/new-version")
def new_version(pd_id: int, req: ProductionDayCreate, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    old = db.query(ProductionDay).filter(ProductionDay.id == pd_id).first()
    if not old:
        raise HTTPException(404, "记录不存在")
    archive_version(db, old, ProductionDayArchive)
    version = generate_version("PD")
    new_pd = ProductionDay(
        year=req.year, month=req.month,
        available_days=req.available_days, work_hours=req.work_hours,
        efficiency_discount=req.efficiency_discount,
        version=version, version_status=1, creator=current_user.real_name,
        remark=req.remark,
    )
    db.add(new_pd)
    db.commit()
    return {"message": "新版本创建成功", "old_version": old.version, "new_version": version, "id": new_pd.id}


@router.post("/{pd_id}/restore")
def restore_production_day(pd_id: int, db: Session = Depends(get_db),
                           current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    archived = db.query(ProductionDayArchive).filter(ProductionDayArchive.id == pd_id).first()
    if not archived:
        raise HTTPException(404, "归档版本不存在")
    current_active = db.query(ProductionDay).filter(
        ProductionDay.year == archived.year,
        ProductionDay.month == archived.month,
        ProductionDay.version_status == 1,
    ).first()
    if current_active:
        archive_version(db, current_active, ProductionDayArchive)
    restored = ProductionDay(
        year=archived.year, month=archived.month,
        available_days=archived.available_days, work_hours=archived.work_hours,
        efficiency_discount=getattr(archived, "efficiency_discount", 1.0),
        version=archived.version, version_status=1,
        creator=current_user.real_name, remark=f"从{archived.version}回溯",
    )
    db.add(restored)
    db.delete(archived)
    db.commit()
    return {"message": f"版本 {restored.version} 已恢复为最新生效"}


@router.delete("/{pd_id}")
def delete_production_day(pd_id: int, db: Session = Depends(get_db),
                          current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(ProductionDay).filter(ProductionDay.id == pd_id).delete()
    db.commit()
    return {"message": "删除成功"}


@router.post("/batch-delete")
def batch_delete_days(ids: list[int], db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(ProductionDay).filter(ProductionDay.id.in_(ids)).delete()
    db.commit()
    return {"message": f"成功删除 {len(ids)} 条"}


@router.post("/upload")
def upload_production_days(file: UploadFile = File(...), db: Session = Depends(get_db),
                           current_user: User = Depends(get_current_user)):
    """批量导入排产天数（适用于所有线体）"""
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    from io import BytesIO
    from openpyxl import load_workbook
    wb = load_workbook(BytesIO(file.file.read()), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        raise HTTPException(400, "Excel至少需要表头+1行数据")

    headers = [str(h).strip() if h else "" for h in rows[0]]
    field_map = {
        "year": ["年份","年","year"], "month": ["月份","月","month"],
        "available_days": ["可用天数","available_days","工作日"],
        "work_hours": ["工作小时","work_hours","日工作小时"],
        "efficiency_discount": ["效率折扣","efficiency_discount","效率"],
        "remark": ["备注","remark"],
    }
    col_map = {}
    for i, h in enumerate(headers):
        for key, aliases in field_map.items():
            if h in aliases:
                col_map[key] = i
                break

    if "year" not in col_map or "month" not in col_map or "available_days" not in col_map:
        raise HTTPException(400, "表头需包含：年份、月份、可用天数")

    data = []
    for row in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        item = {}
        for key, ci in col_map.items():
            val = row[ci] if ci < len(row) and row[ci] is not None else ""
            item[key] = str(val).strip()
        if not item.get("year") or not item.get("month"):
            continue
        try:
            item["year"] = int(float(item["year"]))
            item["month"] = int(float(item["month"]))
            item["available_days"] = int(float(item.get("available_days", 22)))
            item["work_hours"] = float(item.get("work_hours", 8) or 8)
            item["efficiency_discount"] = float(item.get("efficiency_discount", 1.0) or 1.0)
        except (ValueError, TypeError):
            continue
        data.append(item)

    if not data:
        raise HTTPException(400, "未解析到有效数据行")

    created = 0
    for item in data:
        existing = db.query(ProductionDay).filter(
            ProductionDay.year == item["year"],
            ProductionDay.month == item["month"],
            ProductionDay.version_status == 1,
        ).first()
        if existing:
            existing.available_days = item["available_days"]
            existing.work_hours = item["work_hours"]
            existing.efficiency_discount = item.get("efficiency_discount", 1.0)
            existing.remark = item.get("remark", "") or existing.remark
        else:
            version = generate_version("PD")
            db.add(ProductionDay(
                year=item["year"], month=item["month"],
                available_days=item["available_days"], work_hours=item["work_hours"],
                efficiency_discount=item.get("efficiency_discount", 1.0),
                version=version, version_status=1, creator=current_user.real_name,
                remark=item.get("remark", ""),
            ))
            created += 1
    db.commit()
    return {"message": f"导入成功，新建 {created} 条，已存在则更新", "created": created}
