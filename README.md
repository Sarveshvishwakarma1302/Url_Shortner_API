# URL Shortener API

A production-ready URL Shortener REST API built with **FastAPI**, **SQLAlchemy**, and **JWT Authentication**. The application allows users to securely create, manage, and analyze shortened URLs with authentication, analytics, QR code generation, and role-based access.

---

## Features

- User Registration & Login
- JWT Access & Refresh Token Authentication
- Forgot Password & Reset Password
- Create Short URLs
- Custom Short Codes
- URL Redirection
- URL Click Analytics
- QR Code Generation
- Update & Delete URLs
- Search, Sort & Pagination
- Role-Based User Management
- Rate Limiting
- Structured Request Logging
- Health Check Endpoint
- Alembic Database Migrations
- SQLite (Development)
- PostgreSQL (Production)

---

## Tech Stack

- FastAPI
- SQLAlchemy
- Alembic
- SQLite
- PostgreSQL
- Pydantic
- JWT Authentication
- Uvicorn
- Python 3.11+

---

## Installation

Clone the repository:

```bash
git clone <repository-url>
cd URL_SHORTENER
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate the virtual environment:

### Windows

```bash
venv\Scripts\activate
```

### Linux / macOS

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create the environment file:

```bash
cp .env.example .env
```

Update the required environment variables before running the application.

---

## Running the Application

Start the development server:

```bash
uvicorn app.main:app --reload --port 3000
```

The API will be available at:

- **Base URL:** http://localhost:3000
- **Swagger UI:** http://localhost:3000/docs
- **ReDoc:** http://localhost:3000/redoc
- **Health Check:** http://localhost:3000/health

---

## Database Migrations

Apply all migrations:

```bash
alembic upgrade head
```

Create a new migration:

```bash
alembic revision --autogenerate -m "migration message"
```

Apply the migration:

```bash
alembic upgrade head
```

---

## Environment Variables

Example configuration:

```env
DATABASE_URL=sqlite:///./url_shortener.db

JWT_SECRET=your_jwt_secret

REFRESH_TOKEN_SECRET=your_refresh_token_secret

ACCESS_TOKEN_EXPIRE_MINUTES=15

REFRESH_TOKEN_EXPIRE_DAYS=7

FRONTEND_ORIGIN=http://localhost:5173
```

For production, use PostgreSQL:

```env
DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/url_shortener
```

---

## Running Tests

Run all tests:

```bash
pytest
```

Run tests with coverage:

```bash
pytest --cov=app
```

---

## Project Structure

```
URL_SHORTENER/
│
├── alembic/
├── app/
│   ├── api/
│   ├── core/
│   ├── database/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   ├── utils/
│   └── main.py
│
├── tests/
├── .env.example
├── alembic.ini
├── requirements.txt
├── README.md
└── pytest.ini
```

---

## API Documentation

Interactive API documentation is available after starting the server.

- Swagger UI: `/docs`
- ReDoc: `/redoc`

---

## License

This project is intended for educational and learning purposes. You are free to modify and extend it according to your requirements.