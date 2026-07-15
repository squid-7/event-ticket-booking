from flask import Blueprint, jsonify, request
from mysql.connector import Error
from db import get_db_connection

bp = Blueprint('bookings', __name__, url_prefix='/api/bookings')

# Booking endpoints handle ticket purchases, cancellations, and audit logging.
# This module enforces seat availability atomically and writes booking history.
@bp.route('', methods=['POST'])
def create_booking():
    payload = request.get_json() or {}
    customer_id = payload.get('customer_id')
    tier_id = payload.get('tier_id')
    quantity = payload.get('quantity')

    # Validate incoming booking payload before any database work.
    if not customer_id or not tier_id or not quantity:
        return jsonify({'error': 'customer_id, tier_id, and quantity are required'}), 400

    if quantity <= 0:
        return jsonify({'error': 'quantity must be greater than 0'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()

        # Step 1: Lock the selected ticket tier row for update to prevent concurrent seat allocation.
        cursor.execute(
            'SELECT available_seats, price FROM ticket_tiers WHERE tier_id = %s FOR UPDATE',
            (tier_id,),
        )
        tier_row = cursor.fetchone()
        if not tier_row:
            conn.rollback()
            return jsonify({'error': 'Ticket tier not found'}), 404

        available_seats = tier_row['available_seats']
        price = tier_row['price']

        # Step 2: Ensure enough seats are available before booking.
        if available_seats < quantity:
            conn.rollback()
            return jsonify({'error': 'Not enough available seats'}, 409)

        total_amount = float(quantity) * float(price)

        # Step 3: Reduce available seats in ticket_tiers.
        cursor.execute(
            'UPDATE ticket_tiers SET available_seats = available_seats - %s WHERE tier_id = %s',
            (quantity, tier_id),
        )

        # Step 4: Create the booking record.
        cursor.execute(
            'INSERT INTO bookings (customer_id, tier_id, quantity, total_amount, status) '
            'VALUES (%s, %s, %s, %s, %s)',
            (customer_id, tier_id, quantity, total_amount, 'CONFIRMED'),
        )
        booking_id = cursor.lastrowid

        # Step 5: Record the booking action in audit history.
        cursor.execute(
            'INSERT INTO booking_audit (booking_id, action, seats_changed) VALUES (%s, %s, %s)',
            (booking_id, 'BOOKED', quantity),
        )

        # Step 6: Commit the transaction to persist the booking and inventory changes.
        conn.commit()
        return jsonify(
            {
                'booking_id': booking_id,
                'customer_id': customer_id,
                'tier_id': tier_id,
                'quantity': quantity,
                'total_amount': total_amount,
                'status': 'CONFIRMED',
            }
        ), 201
    except Error as exc:
        conn.rollback()
        if exc.errno == 1452:
            return jsonify({'error': 'Customer or ticket tier reference invalid'}), 400
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/<int:booking_id>/cancel', methods=['DELETE'])
def cancel_booking(booking_id):
    # Cancel a confirmed booking, restore seats, and optionally promote the next waitlist entry.
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()

        # Step 1: Load the booking and ensure it is currently confirmed.
        cursor.execute(
            'SELECT booking_id, status, tier_id, quantity FROM bookings WHERE booking_id = %s FOR UPDATE',
            (booking_id,),
        )
        booking = cursor.fetchone()
        if not booking:
            conn.rollback()
            return jsonify({'error': 'Booking not found'}), 404

        if booking['status'] != 'CONFIRMED':
            conn.rollback()
            return jsonify({'error': 'Only confirmed bookings can be cancelled'}), 400

        tier_id = booking['tier_id']
        quantity = booking['quantity']

        # Step 2: Mark the booking as cancelled.
        cursor.execute(
            'UPDATE bookings SET status = %s, cancelled_at = CURRENT_TIMESTAMP WHERE booking_id = %s',
            ('CANCELLED', booking_id),
        )

        # Step 3: Restore the available seats for the ticket tier.
        cursor.execute(
            'UPDATE ticket_tiers SET available_seats = available_seats + %s WHERE tier_id = %s',
            (quantity, tier_id),
        )

        # Step 4: Add a cancellation record to the audit table.
        cursor.execute(
            'INSERT INTO booking_audit (booking_id, action, seats_changed) VALUES (%s, %s, %s)',
            (booking_id, 'CANCELLED', quantity),
        )

        # Step 5: Promote the first waitlist entry for this tier, if any.
        cursor.execute(
            'SELECT waitlist_id, customer_id, requested_qty FROM waitlist '
            'WHERE tier_id = %s AND status = %s '
            'ORDER BY joined_at ASC '
            'LIMIT 1 FOR UPDATE',
            (tier_id, 'WAITING'),
        )
        waitlist_entry = cursor.fetchone()
        if waitlist_entry:
            promote_qty = waitlist_entry['requested_qty']
            cursor.execute(
                'SELECT price, available_seats FROM ticket_tiers WHERE tier_id = %s FOR UPDATE',
                (tier_id,),
            )
            tier_info = cursor.fetchone()
            if tier_info and tier_info['available_seats'] >= promote_qty:
                price = float(tier_info['price'])
                cursor.execute(
                    'UPDATE ticket_tiers SET available_seats = available_seats - %s WHERE tier_id = %s',
                    (promote_qty, tier_id),
                )
                cursor.execute(
                    'UPDATE waitlist SET status = %s WHERE waitlist_id = %s',
                    ('PROMOTED', waitlist_entry['waitlist_id']),
                )
                total_amount = promote_qty * price
                cursor.execute(
                    'INSERT INTO bookings (customer_id, tier_id, quantity, total_amount, status) '
                    'VALUES (%s, %s, %s, %s, %s)',
                    (waitlist_entry['customer_id'], tier_id, promote_qty, total_amount, 'CONFIRMED'),
                )
                promoted_booking_id = cursor.lastrowid
                cursor.execute(
                    'INSERT INTO booking_audit (booking_id, action, seats_changed) VALUES (%s, %s, %s)',
                    (promoted_booking_id, 'BOOKED', promote_qty),
                )
        conn.commit()
        return jsonify({'booking_id': booking_id, 'status': 'CANCELLED'}), 200
    except Error as exc:
        conn.rollback()
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()
