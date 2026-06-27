from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from ..database import get_db
from ..auth import audit

partners_bp = Blueprint('partners', __name__)


@partners_bp.route('/', methods=['GET'])
@jwt_required()
def list_partners():
    type_ = request.args.get('type')
    db = get_db()
    if type_:
        rows = db.execute('SELECT * FROM partners WHERE type = ? ORDER BY name', (type_,)).fetchall()
    else:
        rows = db.execute('SELECT * FROM partners ORDER BY type, name').fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@partners_bp.route('/<int:pid>', methods=['GET'])
@jwt_required()
def get_partner(pid):
    db = get_db()
    partner = db.execute('SELECT * FROM partners WHERE id = ?', (pid,)).fetchone()
    if not partner:
        db.close()
        return jsonify(msg='Not found'), 404

    settlements = db.execute(
        """SELECT ps.*, e.name as event_name
           FROM partner_settlements ps
           LEFT JOIN events e ON ps.event_id = e.id
           WHERE ps.partner_id = ?
           ORDER BY ps.date DESC""",
        (pid,)
    ).fetchall()

    total_earnings = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM partner_settlements WHERE partner_id=? AND status='settled'",
        (pid,)
    ).fetchone()[0]

    pending = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM partner_settlements WHERE partner_id=? AND status='pending'",
        (pid,)
    ).fetchone()[0]

    db.close()
    return jsonify({
        **dict(partner),
        'total_earnings': round(total_earnings, 2),
        'pending': round(pending, 2),
        'settlements': [dict(s) for s in settlements],
    })


@partners_bp.route('/', methods=['POST'])
@jwt_required()
def create_partner():
    data = request.get_json(silent=True) or {}
    name = data.get('name', '').strip()
    if not name:
        return jsonify(msg='name required'), 400

    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO partners (name, type, share_percentage, contact, notes) VALUES (?,?,?,?,?)',
            (name, data.get('type', 'partner'), data.get('share_percentage', 0),
             data.get('contact'), data.get('notes'))
        )
    pid = cur.lastrowid
    db.close()
    audit('create_partner', f'Partner #{pid} {name}')
    return jsonify(id=pid, msg='Created'), 201


@partners_bp.route('/<int:pid>', methods=['PUT'])
@jwt_required()
def update_partner(pid):
    data = request.get_json(silent=True) or {}
    db = get_db()
    row = db.execute('SELECT id FROM partners WHERE id = ?', (pid,)).fetchone()
    if not row:
        db.close()
        return jsonify(msg='Not found'), 404

    fields = {k: data[k] for k in ('name', 'type', 'share_percentage', 'contact', 'notes') if k in data}
    set_clause = ', '.join(f'{k} = ?' for k in fields)
    with db:
        db.execute(f'UPDATE partners SET {set_clause} WHERE id = ?', (*fields.values(), pid))
    db.close()
    audit('update_partner', f'Partner #{pid}')
    return jsonify(msg='Updated')


@partners_bp.route('/<int:pid>', methods=['DELETE'])
@jwt_required()
def delete_partner(pid):
    db = get_db()
    with db:
        db.execute('DELETE FROM partners WHERE id = ?', (pid,))
    db.close()
    audit('delete_partner', f'Partner #{pid}')
    return jsonify(msg='Deleted')


@partners_bp.route('/<int:pid>/settlements', methods=['POST'])
@jwt_required()
def add_settlement(pid):
    data = request.get_json(silent=True) or {}
    amount = data.get('amount')
    date = data.get('date', '').strip()
    if amount is None or not date:
        return jsonify(msg='amount and date required'), 400

    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO partner_settlements (partner_id, event_id, amount, date, status, notes) VALUES (?,?,?,?,?,?)',
            (pid, data.get('event_id'), float(amount), date, data.get('status', 'pending'), data.get('notes'))
        )
    sid = cur.lastrowid
    db.close()
    audit('add_settlement', f'Settlement #{sid} for partner #{pid}')
    return jsonify(id=sid, msg='Created'), 201


@partners_bp.route('/settlements/<int:sid>', methods=['PUT'])
@jwt_required()
def update_settlement(sid):
    data = request.get_json(silent=True) or {}
    db = get_db()
    row = db.execute('SELECT id FROM partner_settlements WHERE id = ?', (sid,)).fetchone()
    if not row:
        db.close()
        return jsonify(msg='Not found'), 404

    fields = {k: data[k] for k in ('amount', 'date', 'status', 'notes', 'event_id') if k in data}
    set_clause = ', '.join(f'{k} = ?' for k in fields)
    with db:
        db.execute(f'UPDATE partner_settlements SET {set_clause} WHERE id = ?', (*fields.values(), sid))
    db.close()
    audit('update_settlement', f'Settlement #{sid}')
    return jsonify(msg='Updated')
