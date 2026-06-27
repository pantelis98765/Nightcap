from functools import wraps
from flask import request, jsonify, current_app
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from .database import get_db


def audit(action, details=None):
    try:
        identity = get_jwt_identity()
    except Exception:
        identity = None

    db = get_db()
    with db:
        db.execute(
            "INSERT INTO audit_log (user_id, username, action, details, ip_address) VALUES (?,?,?,?,?)",
            (
                identity.get('id') if identity else None,
                identity.get('username') if identity else 'anonymous',
                action,
                details,
                request.remote_addr,
            )
        )
    db.close()


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        identity = get_jwt_identity()
        if identity.get('role') != 'admin':
            return jsonify(msg='Admin access required'), 403
        return fn(*args, **kwargs)
    return wrapper
