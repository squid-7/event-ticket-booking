from datetime import date
from flask import Blueprint, jsonify, request
from mysql.connector import Error
from db import get_db_connection

bp = Blueprint('events', __name__, url_prefix='/api/events')

# Event endpoints handle creation, listing, detail retrieval, and status updates.
# Event creation also validates venue capacity against ticket tier totals.
@bp.route('', methods=['POST'])
def create_event():
    payload = request.get_json() or {}
    title = payload.get('title')
    description = payload.get('description')
    venue_id = payload.get('venue_id')
    organizer_id = payload.get('organizer_id')
    event_date = payload.get('event_date')
    event_time = payload.get('event_time')
    status = payload.get('status', 'UPCOMING')
    ticket_tiers = payload.get('ticket_tiers', [])

    if not title or not venue_id or not organizer_id or not event_date or not event_time:
        return jsonify({'error': 'title, venue_id, organizer_id, event_date, and event_time are required'}), 400

    if not isinstance(ticket_tiers, list) or len(ticket_tiers) == 0:
        return jsonify({'error': 'ticket_tiers must be a non-empty list'}), 400

    # The event creation flow checks venue capacity, inserts the event, then inserts tiers.
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()

        cursor.execute('SELECT total_capacity FROM venues WHERE venue_id = %s', (venue_id,))
        venue = cursor.fetchone()
        if not venue:
            conn.rollback()
            return jsonify({'error': 'Venue not found'}), 400

        venue_capacity = venue['total_capacity']
        total_tier_seats = sum(tier.get('total_seats', 0) for tier in ticket_tiers)
        # Ensure the total number of tier seats does not exceed the venue's capacity.
        if total_tier_seats > venue_capacity:
            conn.rollback()
            return jsonify({'error': 'Tier seats exceed venue capacity'}), 400

        cursor.execute(
            'INSERT INTO events (title, description, venue_id, organizer_id, event_date, event_time, status) '
            'VALUES (%s, %s, %s, %s, %s, %s, %s)',
            (title, description, venue_id, organizer_id, event_date, event_time, status),
        )
        event_id = cursor.lastrowid

        insert_tier_sql = (
            'INSERT INTO ticket_tiers (event_id, tier_name, price, total_seats, available_seats) '
            'VALUES (%s, %s, %s, %s, %s)'
        )
        for tier in ticket_tiers:
            tier_name = tier.get('tier_name')
            price = tier.get('price')
            total_seats = tier.get('total_seats')
            available_seats = tier.get('available_seats', total_seats)

            if not tier_name or price is None or total_seats is None:
                conn.rollback()
                return jsonify({'error': 'Each ticket tier needs tier_name, price, and total_seats'}), 400

            cursor.execute(
                insert_tier_sql,
                (event_id, tier_name, price, total_seats, available_seats),
            )

        conn.commit()
        return jsonify({'event_id': event_id, 'title': title, 'status': status}), 201
    except Error as exc:
        conn.rollback()
        if exc.errno == 1452:
            return jsonify({'error': 'Invalid foreign key reference for venue_id or organizer_id'}), 400
        if exc.errno == 1062:
            return jsonify({'error': 'Duplicate ticket tier name for this event'}), 409
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('', methods=['GET'])
def list_events():
    city_id = request.args.get('city_id')
    event_date = request.args.get('event_date')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT e.event_id, e.title, e.description, e.event_date, e.event_time, e.status, '
            'v.venue_id, v.venue_name, c.city_id, c.city_name '
            'FROM events e '
            'JOIN venues v ON e.venue_id = v.venue_id '
            'JOIN cities c ON v.city_id = c.city_id '
            'WHERE e.status = %s '
        )
        params = ['UPCOMING']

        if city_id:
            query += 'AND c.city_id = %s '
            params.append(city_id)

        if event_date:
            query += 'AND e.event_date = %s '
            params.append(event_date)

        query += 'ORDER BY e.event_date, e.event_time'
        cursor.execute(query, tuple(params))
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
                    'description': row['description'],
                    'event_date': row['event_date'].isoformat(),
                    'event_time': event_time,
                    'status': row['status'],
                    'venue': {
                        'venue_id': row['venue_id'],
                        'venue_name': row['venue_name'],
                    },
                    'city': {
                        'city_id': row['city_id'],
                        'city_name': row['city_name'],
                    },
                }
            )
        return jsonify({'events': events}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/<int:event_id>', methods=['GET'])
def get_event(event_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        event_query = (
            'SELECT e.event_id, e.title, e.description, e.event_date, e.event_time, e.status, '
            'v.venue_id, v.venue_name, v.total_capacity, c.city_id, c.city_name, o.organizer_id, o.name AS organizer_name '
            'FROM events e '
            'JOIN venues v ON e.venue_id = v.venue_id '
            'JOIN cities c ON v.city_id = c.city_id '
            'JOIN organizers o ON e.organizer_id = o.organizer_id '
            'WHERE e.event_id = %s'
        )
        cursor.execute(event_query, (event_id,))
        event_row = cursor.fetchone()
        if not event_row:
            return jsonify({'error': 'Event not found'}), 404

        tiers_query = (
            'SELECT tier_id, tier_name, price, total_seats, available_seats '
            'FROM ticket_tiers '
            'WHERE event_id = %s '
            'ORDER BY tier_name'
        )
        cursor.execute(tiers_query, (event_id,))
        tiers = [
            {
                'tier_id': tier['tier_id'],
                'tier_name': tier['tier_name'],
                'price': float(tier['price']),
                'total_seats': tier['total_seats'],
                'available_seats': tier['available_seats'],
            }
            for tier in cursor.fetchall()
        ]

        event_time = event_row['event_time']
        if hasattr(event_time, 'isoformat'):
            event_time = event_time.isoformat()
        else:
            event_time = str(event_time)

        event = {
            'event_id': event_row['event_id'],
            'title': event_row['title'],
            'description': event_row['description'],
            'event_date': event_row['event_date'].isoformat(),
            'event_time': event_time,
            'status': event_row['status'],
            'venue': {
                'venue_id': event_row['venue_id'],
                'venue_name': event_row['venue_name'],
                'total_capacity': event_row['total_capacity'],
            },
            'city': {
                'city_id': event_row['city_id'],
                'city_name': event_row['city_name'],
            },
            'organizer': {
                'organizer_id': event_row['organizer_id'],
                'organizer_name': event_row['organizer_name'],
            },
            'ticket_tiers': tiers,
        }
        return jsonify({'event': event}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/<int:event_id>/status', methods=['PATCH'])
def update_event_status(event_id):
    payload = request.get_json() or {}
    status = payload.get('status')

    if status not in ('UPCOMING', 'ONGOING', 'COMPLETED', 'CANCELLED'):
        return jsonify({'error': 'Invalid status value'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('UPDATE events SET status = %s WHERE event_id = %s', (status, event_id))
        if cursor.rowcount == 0:
            return jsonify({'error': 'Event not found'}), 404
        conn.commit()
        return jsonify({'event_id': event_id, 'status': status}), 200
    except Error as exc:
        conn.rollback()
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()
