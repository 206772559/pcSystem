from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.line import LineBody
from app.schemas import LineCreate, LineUpdate
from app.utils.excel_parser import parse_line_excel

router = APIRouter()

@router.get("/")
def list_lines(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    items = db.query(LineBody).all()
    return [
        {"id": l.id, "line_no": l.line_no, "line_name": l.line_name, "is_active": l.is_active}
        for l in items
    ]

@router.post("/upload")
def upload_line_excel(file: UploadFile = File(...), db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    content = file.file.read()
    result = parse_line_excel(content)
    if result.get("error"):
        raise HTTPException(400, result["error"])

    created = 0
    updated = 0
    for item in result["data"]:
        name = item.get("line_name", "").strip()
        if not name:
            continue
        existing = db.query(LineBody).filter(LineBody.line_name == name).first()
        if existing:
            existing.is_active = True
            updated += 1
        else:
            db.add(LineBody(line_no=name, line_name=name, is_active=True))
            created += 1
    db.commit()
    return {
        "message": f"成功导入 {created} 条，覆盖更新 {updated} 条",
        "count": created, "updated": updated,
    }


@router.post("/batch-delete")
def batch_delete_lines(ids: list[int], db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(LineBody).filter(LineBody.id.in_(ids)).delete()
    db.commit()
    return {"message": f"成功删除 {len(ids)} 条"}


@router.post("/")
def create_line(req: LineCreate, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    line_no = req.line_no or req.line_name
    if db.query(LineBody).filter(LineBody.line_no == line_no).first():
        raise HTTPException(400, "线体已存在")
    line = LineBody(line_no=line_no, line_name=req.line_name, is_active=True)
    db.add(line)
    db.commit()
    return {"message": "创建成功", "id": line.id}

@router.put("/{line_id}")
def update_line(line_id: int, req: LineUpdate, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    line = db.query(LineBody).filter(LineBody.id == line_id).first()
    if not line:
        raise HTTPException(404, "线体不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(line, k, v)
    db.commit()
    return {"message": "更新成功"}

@router.delete("/{line_id}")
def delete_line(line_id: int, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    if current_user.role.role_name not in ("admin", "planner"):
        raise HTTPException(403, "权限不足")
    db.query(LineBody).filter(LineBody.id == line_id).delete()
    db.commit()
    return {"message": "删除成功"}
