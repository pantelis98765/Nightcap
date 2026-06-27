from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from ..database import get_db
from ..auth import audit

fixed_costs_bp = Blueprint('fixed_costs', __name__)


@fixed_costs_bp.route('/', methods=['GET'])
@jwt_required()
def list_fixed_costs():
    db = get_db()
    rows = db.execute('SELECT * FROM fixed_costs ORDER BY category, name').fetchall()
    total = sum(r['amount'] for r in rows)
    db.close()
    return jsonify(items=[dict(r) for r in rows], total=round(total, 2))


@fixed_costs_bp.route('/allocation', methods=['GET'])
@jwt_required()
def allocation():
    """Daily cost allocation across operational days."""
    db = get_db()
    rows = db.execute('SELECT * FROM fixed_costs').fetchall()
    db.close()
    result = []
    for r in rows:
        days = r['operational_days'] or 30
        result.append({**dict(r), 'daily_cost': round(r['amount'] / days, 2)})
    return jsonify(result)


@fixed_costs_bp.route('/', methods=['POST'])
@jwt_required()
def create_fixed_cost():
    data = request.get_json(silent=True) or {}
    name = data.get('name', '').strip()
    amount = data.get('amount')
    if not name or amount is None:
        return jsonify(msg='name and amount required'), 400

    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO fixed_costs (name, amount, category, operational_days) VALUES (?,?,?,?)',
            (name, float(amount), data.get('category'), data.get('operational_days', 30))
        )
    fid = cur.lastrowid
    db.close()
    audit('create_fixed_cost', f'Fixed cost #{fid} {name}')
    return jsonify(id=fid, msg='Created'), 201


@fixed_costs_bp.route('/<int:fid>', methods=['PUT'])
@jwt_required()
def update_fixed_cost(fid):
    data = request.get_json(silent=True) or {}
    db = get_db()
    row = db.execute('SELECT id FROM fixed_costs WHERE id = ?', (fid,)).fetchone()
    if not row:
        db.close()
        return jsonify(msg='Not found'), 404

    fields = {k: data[k] for k in ('name', 'amount', 'category', 'operational_days') if k in data}
    set_clause = ', '.join(f'{k} = ?' for k in fields)
    with db:
        db.execute(f'UPDATE fixed_costs SET {set_clause} WHERE id = ?', (*fields.values(), fid))
    db.close()
    audit('update_fixed_cost', f'Fixed cost #{fid}')
    return jsonify(msg='Updated')


@fixed_costs_bp.route('/<int:fid>', methods=['DELETE'])
@jwt_required()
def delete_fixed_cost(fid):
    db = get_db()
    with db:
        db.execute('DELETE FROM fixed_costs WHERE id = ?', (fid,))
    db.close()
    audit('delete_fixed_cost', f'Fixed cost #{fid}')
    return jsonify(msg='Deleted')
