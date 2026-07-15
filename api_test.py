import urllib.request
import urllib.error
import json

# Simple test script that calls the running Flask API endpoints and prints responses.
def req(method, path, data=None):
    url = 'http://127.0.0.1:5000' + path
    headers = {'Content-Type': 'application/json'} if data else {}
    payload = json.dumps(data).encode('utf-8') if data else None
    req = urllib.request.Request(url, data=payload, headers=headers, method=method)
    try:
        resp = urllib.request.urlopen(req, timeout=10)
        return resp.status, resp.read().decode('utf-8')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8')
    except Exception as e:
        return None, str(e)


def print_result(method, path, data=None):
    status, body = req(method, path, data)
    print(f'--- {method} {path} => {status}')
    print(body)
    print()

print('BEGIN TESTS')
print_result('GET', '/api/health')
print_result('GET', '/api/cities')
print_result('GET', '/api/venues')
print_result('GET', '/api/events')
print_result('GET', '/api/reports/monthly-revenue')
print_result('GET', '/api/reports/top-events')
print_result('GET', '/api/reports/venues/1/events')
status, body = req('POST', '/api/bookings', {'customer_id': 1, 'tier_id': 1, 'quantity': 1})
print('--- POST /api/bookings =>', status)
print(body)
print()
booking_id = None
if status == 201:
    booking_id = json.loads(body).get('booking_id')
if booking_id:
    print_result('DELETE', f'/api/bookings/{booking_id}/cancel')
else:
    print('Skipping cancellation because booking creation failed')
    print()
print_result('POST', '/api/waitlist', {'customer_id': 2, 'tier_id': 2, 'requested_qty': 1})
