from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from ..database import get_db
from ..auth import audit

events_bp = Blueprint('events', __name__)


@events_bp.route('/', methods=['GET'])
@jwt_required()
def list_events():
    status = request.args.get('status')
    db = get_db()
    if status:
        rows = db.execute('SELECT * FROM events WHERE status = ? ORDER BY date DESC', (status,)).fetchall()
    else:
        rows = db.execute('SELECT * FROM events ORDER BY date DESC').fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@events_bp.route('/<int:eid>', methods=['GET'])
@jwt_required()
def get_event(eid):
    db = get_db()
    event = db.execute('SELECT * FROM events WHERE id = ?', (eid,)).fetchone()
    if not event:
        db.close()
        return jsonify(msg='Not found'), 404

    revenue = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE event_id=? AND type='revenue'", (eid,)
    ).fetchone()[0]
    expenses = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE event_id=? AND type='expense'", (eid,)
    ).fetchone()[0]
    transactions = db.execute(
        'SELECT * FROM transactions WHERE event_id = ? ORDER BY date DESC', (eid,)
    ).fetchall()
    db.close()

    return jsonify({
        **dict(event),
        'revenue': round(revenue, 2),
        'expenses': round(expenses, 2),
        'net_income': round(revenue - expenses, 2),
        'transactions': [dict(t) for t in transactions],
    })


@events_bp.route('/', methods=['POST'])
@jwt_required()
def create_event():
    data = request.get_json(silent=True) or {}
    name = data.get('name', '').strip()
    date = data.get('date', '').strip()
    if not name or not date:
        return jsonify(msg='name and date required'), 400

    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO events (name, date, venue, capacity, status, notes) VALUES (?,?,?,?,?,?)',
            (name, date, data.get('venue'), data.get('capacity'), data.get('status', 'upcoming'), data.get('notes'))
        )
    eid = cur.lastrowid
    db.close()
    audit('create_event', f'Event #{eid} {name}')
    return jsonify(id=eid, msg='Created'), 201


@events_bp.route('/<int:eid>', methods=['PUT'])
@jwt_required()
def update_event(eid):
    data = request.get_json(silent=True) or {}
    db = get_db()
    event = db.execute('SELECT id FROM events WHERE id = ?', (eid,)).fetchone()
    if not event:
        db.close()
        return jsonify(msg='Not found'), 404

    fields = {k: data[k] for k in ('name', 'date', 'venue', 'capacity', 'status', 'notes') if k in data}
    if not fields:
        db.close()
        return jsonify(msg='No fields to update'), 400

    set_clause = ', '.join(f'{k} = ?' for k in fields)
    with db:
        db.execute(f'UPDATE events SET {set_clause} WHERE id = ?', (*fields.values(), eid))
    db.close()
    audit('update_event', f'Event #{eid}')
    return jsonify(msg='Updated')


@events_bp.route('/<int:eid>', methods=['DELETE'])
@jwt_required()
def delete_event(eid):
    db = get_db()
    with db:
        db.execute('DELETE FROM events WHERE id = ?', (eid,))
    db.close()
    audit('delete_event', f'Event #{eid}')
    return jsonify(msg='Deleted')
