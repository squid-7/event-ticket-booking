from flask import Blueprint, jsonify, request
from mysql.connector import Error
from db import get_db_connection

bp = Blueprint('venues', __name__, url_prefix='/api/venues')


@bp.route('', methods=['GET'])
def list_venues():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT v.venue_id, v.venue_name, v.address, v.total_capacity, '
            'c.city_id, c.city_name, c.state '
            'FROM venues v '
            'JOIN cities c ON v.city_id = c.city_id '
            'ORDER BY v.venue_name'
        )
        cursor.execute(query)
        venues = [
            {
                'venue_id': row['venue_id'],
                'venue_name': row['venue_name'],
                'address': row['address'],
                'total_capacity': row['total_capacity'],
                'city': {
                    'city_id': row['city_id'],
                    'city_name': row['city_name'],
                    'state': row['state'],
                },
            }
            for row in cursor.fetchall()
        ]
        return jsonify({'venues': venues}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('', methods=['POST'])
def create_venue():
    payload = request.get_json() or {}
    venue_name = payload.get('venue_name')
    city_id = payload.get('city_id')
    address = payload.get('address')
    total_capacity = payload.get('total_capacity')

    if not venue_name or not city_id or not address or not total_capacity:
        return jsonify({'error': 'venue_name, city_id, address, and total_capacity are required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            'INSERT INTO venues (venue_name, city_id, address, total_capacity) VALUES (%s, %s, %s, %s)',
            (venue_name, city_id, address, total_capacity),
        )
        conn.commit()
        return jsonify(
            {
                'venue_id': cursor.lastrowid,
                'venue_name': venue_name,
                'city_id': city_id,
                'address': address,
                'total_capacity': total_capacity,
            }
        ), 201
    except Error as exc:
        conn.rollback()
        if exc.errno == 1452:
            return jsonify({'error': 'City not found for provided city_id'}), 400
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('/<int:venue_id>', methods=['GET'])
def get_venue(venue_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = (
            'SELECT v.venue_id, v.venue_name, v.address, v.total_capacity, '
            'c.city_id, c.city_name, c.state '
            'FROM venues v '
            'JOIN cities c ON v.city_id = c.city_id '
            'WHERE v.venue_id = %s'
        )
        cursor.execute(query, (venue_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({'error': 'Venue not found'}), 404

        venue = {
            'venue_id': row['venue_id'],
            'venue_name': row['venue_name'],
            'address': row['address'],
            'total_capacity': row['total_capacity'],
            'city': {
                'city_id': row['city_id'],
                'city_name': row['city_name'],
                'state': row['state'],
            },
        }
        return jsonify({'venue': venue}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()
