from datetime import date, timedelta
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..database import get_db

dashboard_bp = Blueprint('dashboard', __name__)


def _period_bounds(period):
    today = date.today()
    if period == 'week':
        start = today - timedelta(days=today.weekday())
        end = today
    elif period == 'year':
        start = date(today.year, 1, 1)
        end = today
    else:  # month (default)
        start = date(today.year, today.month, 1)
        end = today
    return str(start), str(end)


@dashboard_bp.route('/', methods=['GET'])
@jwt_required()
def kpis():
    period = request.args.get('period', 'month')
    start, end = _period_bounds(period)

    db = get_db()

    revenue = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='revenue' AND date BETWEEN ? AND ?",
        (start, end)
    ).fetchone()[0]

    expenses = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='expense' AND date BETWEEN ? AND ?",
        (start, end)
    ).fetchone()[0]

    # Previous period for comparison
    delta = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    prev_end = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
    prev_start = (date.fromisoformat(start) - timedelta(days=delta)).isoformat()

    prev_revenue = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='revenue' AND date BETWEEN ? AND ?",
        (prev_start, prev_end)
    ).fetchone()[0]

    prev_expenses = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='expense' AND date BETWEEN ? AND ?",
        (prev_start, prev_end)
    ).fetchone()[0]

    upcoming_events = db.execute(
        "SELECT COUNT(*) FROM events WHERE date >= ? AND status != 'cancelled'",
        (str(date.today()),)
    ).fetchone()[0]

    overdue_invoices = db.execute(
        "SELECT COUNT(*), COALESCE(SUM(amount),0) FROM invoices WHERE status='pending' AND due_date < ?",
        (str(date.today()),)
    ).fetchone()

    recent_transactions = db.execute(
        """SELECT t.id, t.type, t.amount, t.category, t.date, t.description,
                  e.name as event_name
           FROM transactions t
           LEFT JOIN events e ON t.event_id = e.id
           ORDER BY t.created_at DESC LIMIT 10"""
    ).fetchall()

    db.close()

    net = revenue - expenses
    prev_net = prev_revenue - prev_expenses

    def pct_change(current, prev):
        if prev == 0:
            return None
        return round((current - prev) / prev * 100, 1)

    return jsonify({
        'period': period,
        'start': start,
        'end': end,
        'revenue': round(revenue, 2),
        'expenses': round(expenses, 2),
        'net_income': round(net, 2),
        'revenue_change_pct': pct_change(revenue, prev_revenue),
        'expenses_change_pct': pct_change(expenses, prev_expenses),
        'net_change_pct': pct_change(net, prev_net),
        'upcoming_events': upcoming_events,
        'overdue_invoices': {
            'count': overdue_invoices[0],
            'total': round(overdue_invoices[1], 2),
        },
        'recent_transactions': [dict(r) for r in recent_transactions],
    })
