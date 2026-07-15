from flask import Blueprint, jsonify, request
from mysql.connector import Error
from db import get_db_connection

bp = Blueprint('waitlist', __name__, url_prefix='/api/waitlist')

# Waitlist endpoints let users queue for sold-out ticket tiers.
# This keeps registrations in order and connects to cancellation promotion.
@bp.route('', methods=['POST'])
def join_waitlist():
    payload = request.get_json() or {}
    customer_id = payload.get('customer_id')
    tier_id = payload.get('tier_id')
    requested_qty = payload.get('requested_qty')

    if not customer_id or not tier_id or not requested_qty:
        return jsonify({'error': 'customer_id, tier_id, and requested_qty are required'}), 400

    if requested_qty <= 0:
        return jsonify({'error': 'requested_qty must be greater than 0'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT available_seats FROM ticket_tiers WHERE tier_id = %s', (tier_id,))
        tier = cursor.fetchone()
        if not tier:
            return jsonify({'error': 'Ticket tier not found'}), 404

        # Only allow joining the waitlist when no seats are currently available.
        if tier['available_seats'] > 0:
            return jsonify({'error': 'Tier still has available seats; book directly instead'}, 409)

        cursor.execute(
            'INSERT INTO waitlist (customer_id, tier_id, requested_qty) VALUES (%s, %s, %s)',
            (customer_id, tier_id, requested_qty),
        )
        conn.commit()
        return jsonify(
            {
                'waitlist_id': cursor.lastrowid,
                'customer_id': customer_id,
                'tier_id': tier_id,
                'requested_qty': requested_qty,
                'status': 'WAITING',
            }
        ), 201
    except Error as exc:
        conn.rollback()
        if exc.errno == 1452:
            return jsonify({'error': 'Invalid customer_id or tier_id reference'}), 400
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()
