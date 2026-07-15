from flask import Blueprint, jsonify, request
from mysql.connector import Error
from db import get_db_connection

bp = Blueprint('cities', __name__, url_prefix='/api/cities')


@bp.route('', methods=['GET'])
def list_cities():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT city_id, city_name, state FROM cities ORDER BY city_name')
        cities = cursor.fetchall()
        return jsonify({'cities': cities}), 200
    except Error as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@bp.route('', methods=['POST'])
def create_city():
    payload = request.get_json() or {}
    city_name = payload.get('city_name')
    state = payload.get('state')

    if not city_name or not state:
        return jsonify({'error': 'city_name and state are required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            'INSERT INTO cities (city_name, state) VALUES (%s, %s)',
            (city_name, state),
        )
        conn.commit()
        return jsonify({'city_id': cursor.lastrowid, 'city_name': city_name, 'state': state}), 201
    except Error as exc:
        conn.rollback()
        if exc.errno == 1062:
            return jsonify({'error': 'City name already exists'}), 409
        return jsonify({'error': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()
