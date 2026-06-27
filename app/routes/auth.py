import bcrypt
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity

from ..database import get_db
from ..auth import audit, admin_required

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').encode()

    if not username or not password:
        return jsonify(msg='Username and password required'), 400

    db = get_db()
    row = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    db.close()

    if not row or not bcrypt.checkpw(password, row['password_hash'].encode()):
        return jsonify(msg='Invalid credentials'), 401

    token = create_access_token(identity={'id': row['id'], 'username': row['username'], 'role': row['role']})
    audit('login', f'User {username} logged in')
    return jsonify(access_token=token, username=row['username'], role=row['role'])


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    return jsonify(get_jwt_identity())


@auth_bp.route('/users', methods=['GET'])
@admin_required
def list_users():
    db = get_db()
    rows = db.execute('SELECT id, username, role, created_at FROM users').fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@auth_bp.route('/users', methods=['POST'])
@admin_required
def create_user():
    data = request.get_json(silent=True) or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').encode()
    role = data.get('role', 'user')

    if not username or not password:
        return jsonify(msg='Username and password required'), 400

    pw_hash = bcrypt.hashpw(password, bcrypt.gensalt()).decode()
    db = get_db()
    try:
        with db:
            db.execute('INSERT INTO users (username, password_hash, role) VALUES (?,?,?)',
                       (username, pw_hash, role))
        audit('create_user', f'Created user {username}')
        return jsonify(msg='User created'), 201
    except Exception:
        return jsonify(msg='Username already exists'), 409
    finally:
        db.close()


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    identity = get_jwt_identity()
    data = request.get_json(silent=True) or {}
    current = data.get('current_password', '').encode()
    new_pw = data.get('new_password', '').encode()

    if not current or not new_pw:
        return jsonify(msg='Both passwords required'), 400

    db = get_db()
    row = db.execute('SELECT password_hash FROM users WHERE id = ?', (identity['id'],)).fetchone()
    if not row or not bcrypt.checkpw(current, row['password_hash'].encode()):
        db.close()
        return jsonify(msg='Current password incorrect'), 401

    new_hash = bcrypt.hashpw(new_pw, bcrypt.gensalt()).decode()
    with db:
        db.execute('UPDATE users SET password_hash = ? WHERE id = ?', (new_hash, identity['id']))
    db.close()
    audit('change_password', f'User {identity["username"]} changed password')
    return jsonify(msg='Password changed')
