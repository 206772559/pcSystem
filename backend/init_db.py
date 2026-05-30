"""
初始化数据库：创建所有表 + 种子数据（admin账号、角色权限、默认线体）
运行: python init_db.py
"""
import sys
sys.path.insert(0, ".")

from app.core.database import engine, SessionLocal, Base
from app.models import User, Role, Permission, RolePermission, LineBody
from app.core.security import hash_password

def init():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # 创建角色
    if not db.query(Role).first():
        admin_role = Role(role_name="admin", description="管理员")
        planner_role = Role(role_name="planner", description="计划员")
        viewer_role = Role(role_name="viewer", description="查看者")
        db.add_all([admin_role, planner_role, viewer_role])
        db.flush()

        # 创建权限
        resources = ["materials", "lines", "pn_mappings", "bom", "production_days",
                     "trial_changes", "demands", "schedule", "users", "config"]
        actions = ["read", "write", "export", "manage"]
        perm_map = {}
        for res in resources:
            for act in actions:
                p = Permission(resource=res, action=act)
                db.add(p)
                db.flush()
                perm_map[f"{res}_{act}"] = p.id

        # 角色权限
        admin_perms = list(perm_map.values())
        planner_perms = [v for k, v in perm_map.items()
                         if not k.endswith("_manage") and not k.startswith("users") and not k.startswith("config")]
        viewer_perms = [v for k, v in perm_map.items() if k.endswith("_read")]

        for pid in admin_perms:
            db.add(RolePermission(role_id=admin_role.id, permission_id=pid))
        for pid in planner_perms:
            db.add(RolePermission(role_id=planner_role.id, permission_id=pid))
        for pid in viewer_perms:
            db.add(RolePermission(role_id=viewer_role.id, permission_id=pid))

        # 管理员账号
        db.add(User(username="admin", password_hash=hash_password("admin123"),
                     real_name="系统管理员", role_id=admin_role.id))
        db.add(User(username="planner", password_hash=hash_password("planner123"),
                     real_name="计划员", role_id=planner_role.id))
        db.add(User(username="viewer", password_hash=hash_password("viewer123"),
                     real_name="查看者", role_id=viewer_role.id))

    # 默认线体
    if not db.query(LineBody).first():
        default_lines = ["SMT-01", "SMT-02", "ASSY-01", "ASSY-02", "TEST-01", "PACK-01"]
        for ln in default_lines:
            db.add(LineBody(line_no=ln, line_name=ln))

    db.commit()
    db.close()
    print("数据库初始化完成！")
    print("默认账号: admin/admin123 | planner/planner123 | viewer/viewer123")

if __name__ == "__main__":
    init()
