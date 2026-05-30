from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import hash_password
from app.models.user import User, Role
from app.schemas import UserCreate, UserUpdate, UserOut

router = APIRouter()

@router.get("/")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role.role_name != "admin":
        raise HTTPException(403, "权限不足")
    query = db.query(User)
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [
            {
                "id": u.id, "username": u.username, "real_name": u.real_name,
                "role_name": u.role.role_name if u.role else "",
                "role_id": u.role_id, "is_active": u.is_active,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in items
        ],
        "total": total, "page": page, "page_size": page_size,
    }

@router.post("/")
def create_user(req: UserCreate, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    if current_user.role.role_name != "admin":
        raise HTTPException(403, "权限不足")
    if db.query(User).filter(User.username == req.username).first():
        raise HTTPException(400, "用户名已存在")
    user = User(username=req.username, password_hash=hash_password(req.password),
                real_name=req.real_name, role_id=req.role_id)
    db.add(user)
    db.commit()
    return {"message": "创建成功", "id": user.id}

@router.put("/{user_id}")
def update_user(user_id: int, req: UserUpdate, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    if current_user.role.role_name != "admin":
        raise HTTPException(403, "权限不足")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "用户不存在")
    if req.real_name is not None:
        user.real_name = req.real_name
    if req.role_id is not None:
        user.role_id = req.role_id
    if req.is_active is not None:
        user.is_active = req.is_active
    if req.password:
        user.password_hash = hash_password(req.password)
    db.commit()
    return {"message": "更新成功"}

@router.delete("/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    if current_user.role.role_name != "admin":
        raise HTTPException(403, "权限不足")
    if user_id == current_user.id:
        raise HTTPException(400, "不能删除自己")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "用户不存在")
    db.delete(user)
    db.commit()
    return {"message": "删除成功"}


@router.post("/batch-delete")
def batch_delete_users(ids: list[int], db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    if current_user.role.role_name != "admin":
        raise HTTPException(403, "权限不足")
    if current_user.id in ids:
        raise HTTPException(400, "不能删除自己")
    db.query(User).filter(User.id.in_(ids)).delete()
    db.commit()
    return {"message": f"成功删除 {len(ids)} 条"}

@router.get("/roles")
def list_roles(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    roles = db.query(Role).all()
    return [{"id": r.id, "role_name": r.role_name, "description": r.description} for r in roles]
