import pytest
from app import app, bcrypt

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_index_loads(client):
    res = client.get('/')
    assert res.status_code == 200
    assert b'HYstore' in res.data

def test_login_redirect_on_success(client):
    # login with seeded admin user
    res = client.post('/login', data={'email': 'admin@hystore.com', 'password': 'admin123'}, follow_redirects=True)
    assert res.status_code == 200
    assert b'Admin' in res.data or b'admin' in res.data

def test_add_to_cart_redirects(client):
    res = client.get('/add_to_cart/1', follow_redirects=True)
    assert res.status_code == 200
    assert b'Your Cart' in res.data or b'Cart' in res.data

def test_checkout_requires_login(client):
    res = client.get('/checkout')
    assert res.status_code == 302
    assert '/login' in res.location