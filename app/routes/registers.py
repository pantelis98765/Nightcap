from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from ..database import get_db
from ..auth import audit

registers_bp = Blueprint('registers', __name__)


@registers_bp.route('/', methods=['GET'])
@jwt_required()
def list_transactions():
    event_id = request.args.get('event_id')
    type_ = request.args.get('type')
    limit = int(request.args.get('limit', 100))
    offset = int(request.args.get('offset', 0))

    filters, params = [], []
    if event_id:
        filters.append('t.event_id = ?')
        params.append(int(event_id))
    if type_:
        filters.append('t.type = ?')
        params.append(type_)

    where = ('WHERE ' + ' AND '.join(filters)) if filters else ''
    db = get_db()
    rows = db.execute(
        f"""SELECT t.*, e.name as event_name
            FROM transactions t
            LEFT JOIN events e ON t.event_id = e.id
            {where}
            ORDER BY t.date DESC, t.id DESC
            LIMIT ? OFFSET ?""",
        (*params, limit, offset)
    ).fetchall()
    total = db.execute(f'SELECT COUNT(*) FROM transactions t {where}', params).fetchone()[0]
    db.close()
    return jsonify(total=total, items=[dict(r) for r in rows])


@registers_bp.route('/', methods=['POST'])
@jwt_required()
def create_transaction():
    data = request.get_json(silent=True) or {}
    type_ = data.get('type', '')
    amount = data.get('amount')
    date = data.get('date', '')

    if type_ not in ('revenue', 'expense') or amount is None or not date:
        return jsonify(msg='type (revenue|expense), amount, and date required'), 400

    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO transactions (event_id, type, amount, category, date, description) VALUES (?,?,?,?,?,?)',
            (data.get('event_id'), type_, float(amount), data.get('category'), date, data.get('description'))
        )
    tid = cur.lastrowid
    db.close()
    audit('create_transaction', f'Transaction #{tid} {type_} {amount}')
    return jsonify(id=tid, msg='Created'), 201


@registers_bp.route('/<int:tid>', methods=['PUT'])
@jwt_required()
def update_transaction(tid):
    data = request.get_json(silent=True) or {}
    db = get_db()
    row = db.execute('SELECT id FROM transactions WHERE id = ?', (tid,)).fetchone()
    if not row:
        db.close()
        return jsonify(msg='Not found'), 404

    fields = {k: data[k] for k in ('type', 'amount', 'category', 'date', 'description', 'event_id') if k in data}
    set_clause = ', '.join(f'{k} = ?' for k in fields)
    with db:
        db.execute(f'UPDATE transactions SET {set_clause} WHERE id = ?', (*fields.values(), tid))
    db.close()
    audit('update_transaction', f'Transaction #{tid}')
    return jsonify(msg='Updated')


@registers_bp.route('/<int:tid>', methods=['DELETE'])
@jwt_required()
def delete_transaction(tid):
    db = get_db()
    with db:
        db.execute('DELETE FROM transactions WHERE id = ?', (tid,))
    db.close()
    audit('delete_transaction', f'Transaction #{tid}')
    return jsonify(msg='Deleted')


@registers_bp.route('/summary', methods=['GET'])
@jwt_required()
def summary():
    db = get_db()
    rows = db.execute(
        """SELECT category, type, ROUND(SUM(amount),2) as total, COUNT(*) as count
           FROM transactions
           GROUP BY category, type
           ORDER BY total DESC"""
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])
