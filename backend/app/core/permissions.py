from functools import wraps
from fastapi import HTTPException, status

def require_role(*roles: str):
    """装饰器：要求用户具有指定角色之一"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            current_user = kwargs.get("current_user")
            if current_user is None:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未认证")
            if current_user.role and current_user.role.role_name not in roles:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="权限不足")
            return await func(*args, **kwargs)
        return wrapper
    return decorator
