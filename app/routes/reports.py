import csv
import io
from datetime import date

from flask import Blueprint, request, jsonify, Response
from flask_jwt_extended import jwt_required
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors

from ..database import get_db
from ..auth import audit

reports_bp = Blueprint('reports', __name__)


def _get_range():
    start = request.args.get('start', str(date.today().replace(day=1)))
    end = request.args.get('end', str(date.today()))
    return start, end


@reports_bp.route('/summary', methods=['GET'])
@jwt_required()
def summary():
    start, end = _get_range()
    db = get_db()

    revenue = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='revenue' AND date BETWEEN ? AND ?",
        (start, end)
    ).fetchone()[0]
    expenses = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='expense' AND date BETWEEN ? AND ?",
        (start, end)
    ).fetchone()[0]
    by_category = db.execute(
        """SELECT type, category, ROUND(SUM(amount),2) as total
           FROM transactions WHERE date BETWEEN ? AND ?
           GROUP BY type, category ORDER BY total DESC""",
        (start, end)
    ).fetchall()
    events = db.execute(
        """SELECT e.name, e.date,
                  ROUND(COALESCE((SELECT SUM(amount) FROM transactions WHERE event_id=e.id AND type='revenue'),0),2) as revenue,
                  ROUND(COALESCE((SELECT SUM(amount) FROM transactions WHERE event_id=e.id AND type='expense'),0),2) as expenses
           FROM events e WHERE e.date BETWEEN ? AND ? ORDER BY e.date""",
        (start, end)
    ).fetchall()
    db.close()

    return jsonify({
        'start': start,
        'end': end,
        'revenue': round(revenue, 2),
        'expenses': round(expenses, 2),
        'net_income': round(revenue - expenses, 2),
        'by_category': [dict(r) for r in by_category],
        'events': [dict(e) for e in events],
    })


@reports_bp.route('/export/csv', methods=['GET'])
@jwt_required()
def export_csv():
    start, end = _get_range()
    db = get_db()
    rows = db.execute(
        """SELECT t.date, t.type, t.category, t.amount, t.description, e.name as event
           FROM transactions t
           LEFT JOIN events e ON t.event_id = e.id
           WHERE t.date BETWEEN ? AND ?
           ORDER BY t.date""",
        (start, end)
    ).fetchall()
    db.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Date', 'Type', 'Category', 'Amount', 'Description', 'Event'])
    for r in rows:
        writer.writerow([r['date'], r['type'], r['category'] or '', r['amount'],
                         r['description'] or '', r['event'] or ''])

    audit('export_csv', f'{start} to {end}')
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename=nightcap_{start}_{end}.csv'}
    )


@reports_bp.route('/export/pdf', methods=['GET'])
@jwt_required()
def export_pdf():
    start, end = _get_range()
    db = get_db()

    revenue = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='revenue' AND date BETWEEN ? AND ?",
        (start, end)
    ).fetchone()[0]
    expenses = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='expense' AND date BETWEEN ? AND ?",
        (start, end)
    ).fetchone()[0]
    rows = db.execute(
        """SELECT t.date, t.type, t.category, t.amount, t.description, e.name as event
           FROM transactions t
           LEFT JOIN events e ON t.event_id = e.id
           WHERE t.date BETWEEN ? AND ?
           ORDER BY t.date""",
        (start, end)
    ).fetchall()
    db.close()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph('Nightcap Financial Report', styles['Title']))
    story.append(Paragraph(f'Period: {start} to {end}', styles['Normal']))
    story.append(Spacer(1, 0.5*cm))

    summary_data = [
        ['Revenue', f'€{revenue:,.2f}'],
        ['Expenses', f'€{expenses:,.2f}'],
        ['Net Income', f'€{revenue - expenses:,.2f}'],
    ]
    t = Table(summary_data, colWidths=[5*cm, 5*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.lightgrey),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, colors.lightgrey]),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.5*cm))

    story.append(Paragraph('Transactions', styles['Heading2']))
    tx_data = [['Date', 'Type', 'Category', 'Amount', 'Description']]
    for r in rows:
        tx_data.append([
            r['date'], r['type'], r['category'] or '-',
            f'€{r["amount"]:,.2f}', (r['description'] or '')[:40]
        ])
    t2 = Table(tx_data, colWidths=[2.5*cm, 2.5*cm, 3*cm, 2.5*cm, None])
    t2.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')]),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
    ]))
    story.append(t2)

    doc.build(story)
    buf.seek(0)

    audit('export_pdf', f'{start} to {end}')
    return Response(
        buf.read(),
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment; filename=nightcap_{start}_{end}.pdf'}
    )


@reports_bp.route('/audit-log', methods=['GET'])
@jwt_required()
def audit_log():
    limit = int(request.args.get('limit', 100))
    rows = get_db().execute(
        'SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT ?', (limit,)
    ).fetchall()
    return jsonify([dict(r) for r in rows])
