from flask import Blueprint, jsonify
from mysql.connector import Error
from db import get_db_connection

bp = Blueprint('reports', __name__, url_prefix='/api/reports')

# Reporting endpoints summarize revenue, occupancy, and event performance.
# These endpoints are read-only analytics views over bookings and tiers.
@bp.route('/events/<int:event_id>/summary', methods=['GET'])
def event_summary(event_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT tt.tier_id, tt.tier_name, tt.price, tt.total_seats, '
            'COALESCE(SUM(b.quantity), 0) AS seats_sold, '
            'ROUND(COALESCE(SUM(b.quantity), 0) / tt.total_seats * 100, 2) AS occupancy_percentage, '
            'COALESCE(SUM(b.total_amount), 0) AS revenue '
            'FROM ticket_tiers tt '
            'LEFT JOIN bookings b ON tt.tier_id = b.tier_id AND b.status = %s '
            'WHERE tt.event_id = %s '
            'GROUP BY tt.tier_id, tt.tier_name, tt.price, tt.total_seats '
            'ORDER BY tt.tier_name'
        )
        cursor.execute(query, ('CONFIRMED', event_id))
        tiers = [
            {
                'tier_id': row['tier_id'],
                'tier_name': row['tier_name'],
                'price': float(row['price']),
                'total_seats': row['total_seats'],
                'seats_sold': int(row['seats_sold']),
                'occupancy_percentage': float(row['occupancy_percentage']) if row['total_seats'] else 0.0,
                'revenue': float(row['revenue']),
            }
            for row in cursor.fetchall()
        ]
        return jsonify({'event_id': event_id, 'tiers': tiers}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/top-events', methods=['GET'])
def top_events():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT e.event_id, e.title, v.venue_name, '
            'COALESCE(SUM(b.total_amount), 0) AS revenue '
            'FROM events e '
            'JOIN venues v ON e.venue_id = v.venue_id '
            'JOIN ticket_tiers tt ON tt.event_id = e.event_id '
            'LEFT JOIN bookings b ON b.tier_id = tt.tier_id AND b.status = %s '
            'GROUP BY e.event_id, e.title, v.venue_name '
            'ORDER BY revenue DESC '
            'LIMIT 5'
        )
        cursor.execute(query, ('CONFIRMED',))
        events = [
            {
                'event_id': row['event_id'],
                'title': row['title'],
                'venue_name': row['venue_name'],
                'revenue': float(row['revenue']),
            }
            for row in cursor.fetchall()
        ]
        return jsonify({'top_events': events}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/monthly-revenue', methods=['GET'])
def monthly_revenue():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT MONTH(b.booked_at) AS month, YEAR(b.booked_at) AS year, '
            'COUNT(b.booking_id) AS total_bookings, '
            'SUM(b.total_amount) AS total_revenue '
            'FROM bookings b '
            'WHERE b.status = %s '
            'GROUP BY YEAR(b.booked_at), MONTH(b.booked_at) '
            'ORDER BY year DESC, month DESC'
        )
        cursor.execute(query, ('CONFIRMED',))
        revenue = [
            {
                'year': row['year'],
                'month': row['month'],
                'total_bookings': int(row['total_bookings']),
                'total_revenue': float(row['total_revenue']),
            }
            for row in cursor.fetchall()
        ]
        return jsonify({'monthly_revenue': revenue}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/venues/<int:venue_id>/events', methods=['GET'])
def venue_events(venue_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT e.event_id, e.title, e.event_date, e.event_time, e.status, '
            'COALESCE(SUM(b.total_amount), 0) AS revenue '
            'FROM events e '
            'LEFT JOIN ticket_tiers tt ON tt.event_id = e.event_id '
            'LEFT JOIN bookings b ON b.tier_id = tt.tier_id AND b.status = %s '
            'WHERE e.venue_id = %s '
            'GROUP BY e.event_id, e.title, e.event_date, e.event_time, e.status '
            'ORDER BY e.event_date, e.event_time'
        )
        cursor.execute(query, ('CONFIRMED', venue_id))
        events = []
        for row in cursor.fetchall():
            event_time = row['event_time']
            if hasattr(event_time, 'isoformat'):
                event_time = event_time.isoformat()
            else:
                event_time = str(event_time)

            events.append(
                {
                    'event_id': row['event_id'],
                    'title': row['title'],
                    'event_date': row['event_date'].isoformat(),
                    'event_time': event_time,
                    'status': row['status'],
                    'revenue': float(row['revenue']),
                }
            )
        return jsonify({'venue_id': venue_id, 'events': events}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()
