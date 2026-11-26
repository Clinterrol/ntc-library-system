# Library Book Borrowing System (PC15 Milestone 3)
Django web app + Tkinter admin dashboard connected by a JSON API.

## Run from a fresh start
    python -m venv venv
    venv\Scripts\activate          (Windows)   |   source venv/bin/activate  (Mac/Linux)
    pip install django
    python manage.py makemigrations library
    python manage.py migrate
    python manage.py seed_demo          # demo books, staff and member accounts
    python manage.py test               # optional: run the tests
    python manage.py runserver

Then, in a second terminal (same venv):
    python tkinter_dashboard/app.py

Demo logins:  staff `librarian` / `admin12345`   |   member `student1` / `student12345`
Web: http://127.0.0.1:8000/   Admin site: http://127.0.0.1:8000/admin/

## Who owns what
| Member | Files |
|---|---|
| 1 - Models/ORM | library/models.py, library/admin.py, library/services.py, seed_demo.py |
| 2 - Views/Auth | library/views.py, forms.py, urls.py, templates/ |
| 3 - API + Tkinter | library/api.py, api_urls.py, tkinter_dashboard/ |
| 4 - Docs/Defense | README, tests.py, presentation |

## Architecture
Tkinter -> HTTP + JSON (Bearer token) -> library/api.py -> services.py -> models (SQLite)
Browser -> views.py (session login) -> services.py -> models
Both front ends share services.py, so borrowing rules live in one place.

## API (staff token required except login)
POST /api/login/ | GET /api/stats/ | GET /api/categories/ | GET,POST /api/books/
GET,PUT,DELETE /api/books/<id>/ | GET /api/members/ | GET,POST /api/loans/?status=
POST /api/loans/<id>/return/
