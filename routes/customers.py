from flask import Blueprint, jsonify, request
from mysql.connector import Error
from db import get_db_connection

bp = Blueprint('customers', __name__, url_prefix='/api/customers')


@bp.route('', methods=['POST'])
def create_customer():
    payload = request.get_json() or {}
    full_name = payload.get('full_name')
    email = payload.get('email')
    phone = payload.get('phone')

    if not full_name or not email:
        return jsonify({'error': 'full_name and email are required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            'INSERT INTO customers (full_name, email, phone) VALUES (%s, %s, %s)',
            (full_name, email, phone),
        )
        conn.commit()
        return jsonify(
            {
                'customer_id': cursor.lastrowid,
                'full_name': full_name,
                'email': email,
                'phone': phone,
            }
        ), 201
    except Error as exc:
        conn.rollback()
        if exc.errno == 1062:
            return jsonify({'error': 'Customer email already exists'}), 409
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/<int:customer_id>/bookings', methods=['GET'])
def get_customer_bookings(customer_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT b.booking_id, b.quantity, b.total_amount, b.status, b.booked_at, b.cancelled_at, '
            'e.event_id, e.title AS event_title, e.event_date, e.event_time, '
            'tt.tier_id, tt.tier_name, tt.price '
            'FROM bookings b '
            'JOIN ticket_tiers tt ON b.tier_id = tt.tier_id '
            'JOIN events e ON tt.event_id = e.event_id '
            'WHERE b.customer_id = %s '
            'ORDER BY b.booked_at DESC'
        )
        cursor.execute(query, (customer_id,))
        bookings = [
            {
                'booking_id': row['booking_id'],
                'quantity': row['quantity'],
                'total_amount': float(row['total_amount']),
                'status': row['status'],
                'booked_at': row['booked_at'].isoformat(),
                'cancelled_at': row['cancelled_at'].isoformat() if row['cancelled_at'] else None,
                'event': {
                    'event_id': row['event_id'],
                    'title': row['event_title'],
                    'event_date': row['event_date'].isoformat(),
                    'event_time': row['event_time'].isoformat(),
                },
                'ticket_tier': {
                    'tier_id': row['tier_id'],
                    'tier_name': row['tier_name'],
                    'price': float(row['price']),
                },
            }
            for row in cursor.fetchall()
        ]
        return jsonify({'bookings': bookings}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()
