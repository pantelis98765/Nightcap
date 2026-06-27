from datetime import date
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from ..database import get_db
from ..auth import audit

vendors_bp = Blueprint('vendors', __name__)


@vendors_bp.route('/', methods=['GET'])
@jwt_required()
def list_vendors():
    db = get_db()
    rows = db.execute('SELECT * FROM vendors ORDER BY name').fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@vendors_bp.route('/<int:vid>', methods=['GET'])
@jwt_required()
def get_vendor(vid):
    db = get_db()
    vendor = db.execute('SELECT * FROM vendors WHERE id = ?', (vid,)).fetchone()
    if not vendor:
        db.close()
        return jsonify(msg='Not found'), 404

    today = str(date.today())
    invoices = db.execute(
        'SELECT * FROM invoices WHERE vendor_id = ? ORDER BY due_date DESC', (vid,)
    ).fetchall()
    total_outstanding = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM invoices WHERE vendor_id=? AND status='pending'", (vid,)
    ).fetchone()[0]
    overdue = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM invoices WHERE vendor_id=? AND status='pending' AND due_date < ?",
        (vid, today)
    ).fetchone()[0]
    db.close()

    return jsonify({
        **dict(vendor),
        'total_outstanding': round(total_outstanding, 2),
        'overdue': round(overdue, 2),
        'invoices': [dict(i) for i in invoices],
    })


@vendors_bp.route('/', methods=['POST'])
@jwt_required()
def create_vendor():
    data = request.get_json(silent=True) or {}
    name = data.get('name', '').strip()
    if not name:
        return jsonify(msg='name required'), 400

    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO vendors (name, contact, payment_terms, notes) VALUES (?,?,?,?)',
            (name, data.get('contact'), data.get('payment_terms', 30), data.get('notes'))
        )
    vid = cur.lastrowid
    db.close()
    audit('create_vendor', f'Vendor #{vid} {name}')
    return jsonify(id=vid, msg='Created'), 201


@vendors_bp.route('/<int:vid>', methods=['PUT'])
@jwt_required()
def update_vendor(vid):
    data = request.get_json(silent=True) or {}
    db = get_db()
    row = db.execute('SELECT id FROM vendors WHERE id = ?', (vid,)).fetchone()
    if not row:
        db.close()
        return jsonify(msg='Not found'), 404

    fields = {k: data[k] for k in ('name', 'contact', 'payment_terms', 'notes') if k in data}
    set_clause = ', '.join(f'{k} = ?' for k in fields)
    with db:
        db.execute(f'UPDATE vendors SET {set_clause} WHERE id = ?', (*fields.values(), vid))
    db.close()
    audit('update_vendor', f'Vendor #{vid}')
    return jsonify(msg='Updated')


@vendors_bp.route('/<int:vid>', methods=['DELETE'])
@jwt_required()
def delete_vendor(vid):
    db = get_db()
    with db:
        db.execute('DELETE FROM vendors WHERE id = ?', (vid,))
    db.close()
    audit('delete_vendor', f'Vendor #{vid}')
    return jsonify(msg='Deleted')


@vendors_bp.route('/<int:vid>/invoices', methods=['POST'])
@jwt_required()
def add_invoice(vid):
    data = request.get_json(silent=True) or {}
    amount = data.get('amount')
    due_date = data.get('due_date', '').strip()
    if amount is None or not due_date:
        return jsonify(msg='amount and due_date required'), 400

    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO invoices (vendor_id, amount, due_date, status, description) VALUES (?,?,?,?,?)',
            (vid, float(amount), due_date, data.get('status', 'pending'), data.get('description'))
        )
    iid = cur.lastrowid
    db.close()
    audit('add_invoice', f'Invoice #{iid} for vendor #{vid}')
    return jsonify(id=iid, msg='Created'), 201


@vendors_bp.route('/invoices', methods=['GET'])
@jwt_required()
def list_invoices():
    status = request.args.get('status')
    today = str(date.today())
    db = get_db()

    if status == 'overdue':
        rows = db.execute(
            """SELECT i.*, v.name as vendor_name FROM invoices i
               JOIN vendors v ON i.vendor_id = v.id
               WHERE i.status='pending' AND i.due_date < ?
               ORDER BY i.due_date""",
            (today,)
        ).fetchall()
    elif status:
        rows = db.execute(
            """SELECT i.*, v.name as vendor_name FROM invoices i
               JOIN vendors v ON i.vendor_id = v.id
               WHERE i.status = ?
               ORDER BY i.due_date DESC""",
            (status,)
        ).fetchall()
    else:
        rows = db.execute(
            """SELECT i.*, v.name as vendor_name FROM invoices i
               JOIN vendors v ON i.vendor_id = v.id
               ORDER BY i.due_date DESC"""
        ).fetchall()

    db.close()
    return jsonify([dict(r) for r in rows])


@vendors_bp.route('/invoices/<int:iid>', methods=['PUT'])
@jwt_required()
def update_invoice(iid):
    data = request.get_json(silent=True) or {}
    db = get_db()
    row = db.execute('SELECT id FROM invoices WHERE id = ?', (iid,)).fetchone()
    if not row:
        db.close()
        return jsonify(msg='Not found'), 404

    fields = {k: data[k] for k in ('amount', 'due_date', 'status', 'description') if k in data}
    set_clause = ', '.join(f'{k} = ?' for k in fields)
    with db:
        db.execute(f'UPDATE invoices SET {set_clause} WHERE id = ?', (*fields.values(), iid))
    db.close()
    audit('update_invoice', f'Invoice #{iid} -> {data.get("status", "")}')
    return jsonify(msg='Updated')
