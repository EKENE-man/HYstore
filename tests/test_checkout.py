import sqlite3
import pytest
from app import app, db

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def db_query(sql, params=()):
    conn = sqlite3.connect('dev.db')
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    return rows

import uuid

def test_register_and_checkout_flow(client):
    # use a unique email so tests are idempotent
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"

    # register a new user
    client.post('/register', data={'name': 'Test User', 'email': email, 'password': 'pass123'})
    # login
    rv = client.post('/login', data={'email': email, 'password': 'pass123'}, follow_redirects=True)
    assert b'My Orders' in rv.data or b'Logout' in rv.data

    # add product to cart (product id 1 exists from seed)
    client.get('/add_to_cart/1', follow_redirects=True)
    # checkout
    rv = client.post('/checkout', data={'address': '123 Street', 'phone': '0800000000'}, follow_redirects=True)
    assert b'My Orders' in rv.data

    # verify order exists in DB
    rows = db_query('SELECT id, total FROM orders WHERE user_id=(SELECT id FROM users WHERE email=?)', (email,))
    assert len(rows) >= 1


def test_checkout_empty_cart_redirects(client):
    # ensure no cart in session
    rv = client.get('/checkout')
    # should redirect to login (not logged in) - status 302
    assert rv.status_code == 302 or b'login' in rv.data


def test_invalid_product_addition(client):
    # try adding a non-existing product id
    rv = client.get('/add_to_cart/9999', follow_redirects=True)
    # should not crash, should show cart page
    assert rv.status_code == 200
    assert b'Cart' in rv.data or b'Your Cart' in rv.data
