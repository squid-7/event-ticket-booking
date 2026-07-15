# Event Ticket Booking & Venue Management System

## Project Description

A backend-only REST API built with Python and Flask to demonstrate database design and transaction management for an event ticket booking and venue management system. This project uses raw SQL queries with `mysql-connector-python` and a MySQL database.

## Tech Stack

- Python
- Flask
- MySQL
- mysql-connector-python
- python-dotenv

## Setup Instructions

1. Install Python dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Create a MySQL database named `event_booking_db` or update `event_booking/.env` with your database name.

3. Load the schema and seed data:

   ```bash
   mysql -u root -p event_booking_db < schema.sql
   mysql -u root -p event_booking_db < seed.sql
   ```

4. Run the Flask app:

   ```bash
   python app.py
   ```

5. Access the API at `http://localhost:5000`.

## Environment

Store database credentials in `event_booking/.env`:

```text
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=event_booking_db
```

## API Endpoints

### Cities & Venues

- `POST /api/cities` — Add a city
- `GET /api/cities` — List all cities
- `POST /api/venues` — Add a venue
- `GET /api/venues` — List all venues with city name
- `GET /api/venues/<venue_id>` — Venue detail

### Organizers

- `POST /api/organizers` — Register organizer
- `GET /api/organizers/<id>/events` — All events by organizer

### Events

- `POST /api/events` — Create event + ticket tiers in one request
- `GET /api/events` — List upcoming events; optional query params: `city_id`, `event_date`
- `GET /api/events/<event_id>` — Event detail with tier availability
- `PATCH /api/events/<event_id>/status` — Update event status

### Customers

- `POST /api/customers` — Register customer
- `GET /api/customers/<id>/bookings` — Booking history with event and tier info

### Bookings

- `POST /api/bookings` — Book tickets
- `DELETE /api/bookings/<booking_id>/cancel` — Cancel booking
- `POST /api/waitlist` — Join a waitlist for sold-out tiers

### Reports

- `GET /api/reports/events/<event_id>/summary` — Event tier summary
- `GET /api/reports/top-events` — Top 5 events by revenue
- `GET /api/reports/monthly-revenue` — Revenue and booking count by month
- `GET /api/reports/venues/<venue_id>/events` — Events at a venue with revenue

### Waitlists

- `POST /api/waitlist` — Join waitlist for sold-out tier

## Booking Transaction Explained

The booking endpoint uses a manual transaction:

1. `SELECT available_seats FROM ticket_tiers WHERE tier_id = %s FOR UPDATE` to lock the ticket tier row.
2. Check if `available_seats >= quantity`.
3. `UPDATE ticket_tiers SET available_seats = available_seats - quantity`.
4. Insert the booking record into `bookings`.
5. Insert an audit entry into `booking_audit`.
6. Commit the transaction, or rollback on failure.

This ensures concurrent bookings cannot oversell seats.

## Top Events Revenue Query

```sql
SELECT e.event_id, e.title, v.venue_name, COALESCE(SUM(b.total_amount), 0) AS revenue
FROM events e
JOIN venues v ON e.venue_id = v.venue_id
JOIN ticket_tiers tt ON tt.event_id = e.event_id
LEFT JOIN bookings b ON b.tier_id = tt.tier_id AND b.status = 'CONFIRMED'
GROUP BY e.event_id, e.title, v.venue_name
ORDER BY revenue DESC
LIMIT 5;
```

## Project Summary

This project is a backend-only booking system for events and venues. It demonstrates:

- Raw SQL usage with `mysql-connector-python` instead of an ORM.
- Transactional booking logic using `SELECT ... FOR UPDATE` to prevent overselling.
- Waitlist support with automatic promotion on seat cancellation.
- Venue capacity validation during event creation.
- Analytics endpoints for revenue, top events, and venue event summaries.

## Testing the API

Run the app with:

```bash
python app.py
```

Then execute the API smoke test script from the project root:

```bash
python api_test.py
```

This script validates the main endpoints, including booking creation, cancellation, and report queries.

## Notes

- The local database must be loaded with `schema.sql` and `seed.sql` before running.
- Environment variables are managed in `.env`.
- The repository has been pushed to GitHub at `https://github.com/squid-7/event-ticket-booking`.
