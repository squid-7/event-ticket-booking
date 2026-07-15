from flask import Blueprint, jsonify, request
from mysql.connector import Error
from db import get_db_connection

bp = Blueprint('organizers', __name__, url_prefix='/api/organizers')


@bp.route('', methods=['POST'])
def create_organizer():
    payload = request.get_json() or {}
    name = payload.get('name')
    email = payload.get('email')
    phone = payload.get('phone')

    if not name or not email:
        return jsonify({'error': 'name and email are required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            'INSERT INTO organizers (name, email, phone) VALUES (%s, %s, %s)',
            (name, email, phone),
        )
        conn.commit()
        return jsonify(
            {
                'organizer_id': cursor.lastrowid,
                'name': name,
                'email': email,
                'phone': phone,
            }
        ), 201
    except Error as exc:
        conn.rollback()
        if exc.errno == 1062:
            return jsonify({'error': 'Organizer email already exists'}), 409
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/<int:organizer_id>/events', methods=['GET'])
def get_organizer_events(organizer_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT e.event_id, e.title, e.description, e.event_date, e.event_time, e.status, '
            'v.venue_id, v.venue_name, c.city_id, c.city_name '
            'FROM events e '
            'JOIN venues v ON e.venue_id = v.venue_id '
            'JOIN cities c ON v.city_id = c.city_id '
            'WHERE e.organizer_id = %s '
            'ORDER BY e.event_date, e.event_time'
        )
        cursor.execute(query, (organizer_id,))
        events = [
            {
                'event_id': row['event_id'],
                'title': row['title'],
                'description': row['description'],
                'event_date': row['event_date'].isoformat(),
                'event_time': row['event_time'].isoformat(),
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
            for row in cursor.fetchall()
        ]
        return jsonify({'events': events}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()
