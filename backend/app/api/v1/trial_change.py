from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.production_day import TrialLineChange
from app.schemas import TrialChangeCreate

router = APIRouter()


def _serialize(i):
    return {
        "id": i.id, "line_no": i.line_no, "plan_month": i.plan_month,
        "trial_qty": i.trial_qty, "trial_time_per": i.trial_time_per or 0,
        "change_times": i.change_times, "change_time_per": i.change_time_per or 0,
        "maintenance_time": i.maintenance_time or 0,
        "remark": i.remark, "creator": i.creator or "",
        "created_at": i.created_at.isoformat() if i.created_at else None,
    }


@router.get("/")
def list_trial_changes(
    plan_month: str = "", line_no: str = "",
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(TrialLineChange)
    if plan_month:
        query = query.filter(TrialLineChange.plan_month == plan_month)
    if line_no:
        nos = [x.strip() for x in line_no.split(",") if x.strip()]
        if nos:
            query = query.filter(TrialLineChange.line_no.in_(nos))
    total = query.count()
    items = query.order_by(TrialLineChange.plan_month.asc(), TrialLineChange.line_no.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [_serialize(i) for i in items], "total": total, "page": page, "page_size": page_size}


@router.post("/")
def create_trial_change(req: TrialChangeCreate, db: Session = Depends(get_db),
                         current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    existing = db.query(TrialLineChange).filter(
        TrialLineChange.line_no == req.line_no,
        TrialLineChange.plan_month == req.plan_month,
    ).first()
    if existing:
        raise HTTPException(400, f"线体 {req.line_no} 在 {req.plan_month} 已有记录，请直接编辑")
    tc = TrialLineChange(
        line_no=req.line_no, plan_month=req.plan_month,
        trial_qty=req.trial_qty, trial_time_per=req.trial_time_per,
        change_times=req.change_times, change_time_per=req.change_time_per,
        maintenance_time=req.maintenance_time,
        creator=current_user.real_name, remark=req.remark,
    )
    db.add(tc)
    db.commit()
    return {"message": "创建成功", "id": tc.id}


@router.put("/{tc_id}")
def update_trial_change(tc_id: int, req: TrialChangeCreate, db: Session = Depends(get_db),
                         current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    tc = db.query(TrialLineChange).filter(TrialLineChange.id == tc_id).first()
    if not tc:
        raise HTTPException(404, "记录不存在")
    tc.line_no = req.line_no
    tc.plan_month = req.plan_month
    tc.trial_qty = req.trial_qty
    tc.trial_time_per = req.trial_time_per
    tc.change_times = req.change_times
    tc.change_time_per = req.change_time_per
    tc.maintenance_time = req.maintenance_time
    tc.remark = req.remark
    db.commit()
    return {"message": "更新成功"}


@router.delete("/{tc_id}")
def delete_trial_change(tc_id: int, db: Session = Depends(get_db),
                        current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(TrialLineChange).filter(TrialLineChange.id == tc_id).delete()
    db.commit()
    return {"message": "删除成功"}


@router.post("/batch-delete")
def batch_delete_changes(ids: list[int], db: Session = Depends(get_db),
                         current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(TrialLineChange).filter(TrialLineChange.id.in_(ids)).delete()
    db.commit()
    return {"message": f"成功删除 {len(ids)} 条"}


@router.post("/upload")
def upload_trial_changes(file: UploadFile = File(...), db: Session = Depends(get_db),
                         current_user: User = Depends(get_current_user)):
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
        "plan_month": ["月份","排产月份","plan_month"],
        "line_no": ["线体","line_no"],
        "trial_qty": ["试产次数","trial_qty"],
        "trial_time_per": ["单次试产时间","trial_time_per"],
        "change_times": ["换线次数","change_times"],
        "change_time_per": ["单次换线时间","change_time_per"],
        "maintenance_time": ["保养时间","maintenance_time"],
        "remark": ["备注","remark"],
    }
    col_map = {}
    for i, h in enumerate(headers):
        for key, aliases in field_map.items():
            if h in aliases:
                col_map[key] = i
                break

    if "line_no" not in col_map or "plan_month" not in col_map:
        raise HTTPException(400, "表头需包含：月份、线体")

    data = []
    for row in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        item = {}
        for key, ci in col_map.items():
            val = row[ci] if ci < len(row) and row[ci] is not None else ""
            item[key] = str(val).strip()
        if not item.get("line_no") or not item.get("plan_month"):
            continue
        for fk in ["trial_qty", "change_times"]:
            try: item[fk] = int(float(item.get(fk, 0)))
            except: item[fk] = 0
        for fk in ["trial_time_per", "change_time_per", "maintenance_time"]:
            try: item[fk] = float(item.get(fk, 0))
            except: item[fk] = 0
        item.setdefault("remark", "")
        data.append(item)

    if not data:
        raise HTTPException(400, "未解析到有效数据行")

    created = 0
    updated = 0
    for item in data:
        existing = db.query(TrialLineChange).filter(
            TrialLineChange.line_no == item["line_no"],
            TrialLineChange.plan_month == item["plan_month"],
        ).first()
        if existing:
            existing.trial_qty = item["trial_qty"]
            existing.trial_time_per = item["trial_time_per"]
            existing.change_times = item["change_times"]
            existing.change_time_per = item["change_time_per"]
            existing.maintenance_time = item["maintenance_time"]
            existing.remark = item.get("remark", "") or existing.remark
            updated += 1
        else:
            db.add(TrialLineChange(
                line_no=item["line_no"], plan_month=item["plan_month"],
                trial_qty=item["trial_qty"], trial_time_per=item["trial_time_per"],
                change_times=item["change_times"], change_time_per=item["change_time_per"],
                maintenance_time=item["maintenance_time"],
                creator=current_user.real_name, remark=item.get("remark", ""),
            ))
            created += 1
    db.commit()
    return {"message": f"导入成功，新建 {created} 条，更新 {updated} 条", "created": created, "updated": updated}
