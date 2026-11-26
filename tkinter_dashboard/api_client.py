"""Thin client for the Django JSON API. Standard library only (no `requests` needed)."""
import json
import urllib.error
import urllib.request

BASE_URL = "http://127.0.0.1:8000/api"


class ApiError(Exception):
    """Any failure talking to the server, with a message safe to show the user."""


class ApiClient:
    def __init__(self, base_url=BASE_URL):
        self.base_url = base_url
        self.token = None

    def _request(self, method, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(self.base_url + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                message = json.loads(e.read()).get("error", f"HTTP {e.code}")
            except (ValueError, AttributeError):
                message = f"HTTP {e.code}"
            raise ApiError(message) from None
        except (urllib.error.URLError, TimeoutError):
            raise ApiError("Cannot reach the server. Is `python manage.py runserver` running?") from None

    # auth
    def login(self, username, password):
        self.token = self._request("POST", "/login/", {"username": username, "password": password})["token"]

    # reads
    def stats(self):
        return self._request("GET", "/stats/")

    def categories(self):
        return self._request("GET", "/categories/")["results"]

    def books(self):
        return self._request("GET", "/books/")["results"]

    def members(self):
        return self._request("GET", "/members/")["results"]

    def loans(self, status="all"):
        return self._request("GET", f"/loans/?status={status}")["results"]

    # writes
    def add_book(self, data):
        return self._request("POST", "/books/", data)

    def update_book(self, book_id, data):
        return self._request("PUT", f"/books/{book_id}/", data)

    def delete_book(self, book_id):
        return self._request("DELETE", f"/books/{book_id}/")

    def issue_loan(self, book_id, student_id):
        return self._request("POST", "/loans/", {"book_id": book_id, "student_id": student_id})

    def return_loan(self, loan_id):
        return self._request("POST", f"/loans/{loan_id}/return/")
