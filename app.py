from flask import Flask, jsonify
from routes.cities import bp as cities_bp
from routes.venues import bp as venues_bp
from routes.organizers import bp as organizers_bp
from routes.events import bp as events_bp
from routes.customers import bp as customers_bp
from routes.bookings import bp as bookings_bp
from routes.waitlist import bp as waitlist_bp
from routes.reports import bp as reports_bp


def create_app():
    # Create the Flask application and register route blueprints.
    # Each blueprint is responsible for one part of the event booking API.
    app = Flask(__name__)

    app.register_blueprint(cities_bp)
    app.register_blueprint(venues_bp)
    app.register_blueprint(organizers_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(customers_bp)
    app.register_blueprint(bookings_bp)
    app.register_blueprint(waitlist_bp)
    app.register_blueprint(reports_bp)

    @app.route('/api/health', methods=['GET'])
    def health_check():
        return jsonify({'status': 'ok', 'message': 'Event Booking API is running'})

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=True)
