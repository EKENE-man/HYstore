# HYstore

Lightweight Flask e‑commerce demo app (development-ready)

## Requirements
- Python 3.10+ (tested with 3.11)
- pip
- Optionally MySQL (app falls back to SQLite `dev.db` when MySQL is not available)

## Setup (dev)
1. Clone the repo and change into project directory.
2. Create a virtualenv:
   - python -m venv venv
   - venv\Scripts\activate  (Windows)
3. Install packages:
   - pip install -r requirement.txt
4. Run the app:
   - python app.py
   - Open http://127.0.0.1:5000

## Admin (dev)
- A seeded admin user is created for development when using the fallback SQLite DB:
  - email: admin@hystore.com
  - password: admin123

## Notes
- The app will attempt to connect to a MySQL database named `hystore_db`. If it cannot connect it will create and use an SQLite database at `dev.db` and seed sample products and an admin user.
- To use MySQL, create the `hystore_db` database and configure credentials in `app.py`.

## Tests
- Basic pytest tests are included in `tests/`. Run:
  - pytest -q

## Security
- This project is a demo. Do not use the development server in production.
- Passwords are hashed with Flask-Bcrypt.

---
Any questions or changes you want next? (I can add CI, more tests, or UI polish.)