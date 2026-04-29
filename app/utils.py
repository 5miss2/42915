from functools import wraps
from flask_jwt_extended import get_jwt_identity
from flask import jsonify
from app.models import User, UserRole

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user:
                return jsonify({'message': '用户不存在'}), 404
            if user.role not in roles:
                return jsonify({'message': '权限不足'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def admin_required(f):
    return role_required(UserRole.ADMIN.value)(f)

def teacher_required(f):
    return role_required(UserRole.TEACHER.value, UserRole.ADMIN.value)(f)

def parent_required(f):
    return role_required(UserRole.PARENT.value, UserRole.ADMIN.value)(f)

def get_current_user():
    user_id = get_jwt_identity()
    return User.query.get(user_id)
