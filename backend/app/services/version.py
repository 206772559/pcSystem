from datetime import datetime
from sqlalchemy.orm import Session

def generate_version(prefix: str) -> str:
    """生成版本号：前缀 + 年月日时分，如 PD202605271530"""
    now = datetime.now()
    return f"{prefix}{now.strftime('%Y%m%d%H%M')}"

def archive_version(db: Session, active_record, archive_model):
    """将当前生效版本移动到归档表"""
    archive = archive_model()
    for col in active_record.__table__.columns:
        col_name = col.name
        if col_name not in ("id",):
            setattr(archive, col_name, getattr(active_record, col_name))
    archive.version_status = 0
    db.add(archive)
    db.delete(active_record)
    db.flush()
