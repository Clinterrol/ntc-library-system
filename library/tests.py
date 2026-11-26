import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Book, BorrowRecord, Category, Member
from .services import LoanError, borrow_book, return_book


class BaseCase(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Programming")
        self.book = Book.objects.create(title="Py", author="A", isbn="111", category=self.cat,
                                        copies_total=1, copies_available=1)
        self.user = User.objects.create_user("stu", password="pw12345pw")
        self.member = Member.objects.create(user=self.user, student_id="S1")


class ServiceTests(BaseCase):
    def test_borrow_and_return(self):
        record = borrow_book(self.book.pk, self.member)
        self.book.refresh_from_db()
        self.assertEqual(self.book.copies_available, 0)
        return_book(record.pk)
        self.book.refresh_from_db()
        self.assertEqual(self.book.copies_available, 1)

    def test_cannot_borrow_when_none_left(self):
        borrow_book(self.book.pk, self.member)
        other = Member.objects.create(user=User.objects.create_user("b", password="pw12345pw"), student_id="S2")
        with self.assertRaises(LoanError):
            borrow_book(self.book.pk, other)

    def test_overdue_flag(self):
        r = BorrowRecord.objects.create(book=self.book, member=self.member,
                                        due_date=timezone.localdate() - timedelta(days=1))
        self.assertTrue(r.is_overdue)


class WebTests(BaseCase):
    def test_borrow_requires_login(self):
        resp = self.client.post(reverse("borrow", args=[self.book.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp.url)

    def test_member_can_borrow(self):
        self.client.login(username="stu", password="pw12345pw")
        self.client.post(reverse("borrow", args=[self.book.pk]))
        self.assertEqual(BorrowRecord.objects.count(), 1)


class ApiTests(BaseCase):
    def setUp(self):
        super().setUp()
        User.objects.create_user("lib", password="pw12345pw", is_staff=True)

    def token(self):
        r = self.client.post("/api/login/", json.dumps({"username": "lib", "password": "pw12345pw"}),
                             content_type="application/json")
        return r.json()["token"]

    def test_non_staff_cannot_login(self):
        r = self.client.post("/api/login/", json.dumps({"username": "stu", "password": "pw12345pw"}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 401)

    def test_books_needs_token(self):
        self.assertEqual(self.client.get("/api/books/").status_code, 401)

    def test_issue_and_return_loan(self):
        h = {"HTTP_AUTHORIZATION": f"Bearer {self.token()}"}
        r = self.client.post("/api/loans/", json.dumps({"book_id": self.book.pk, "student_id": "S1"}),
                             content_type="application/json", **h)
        self.assertEqual(r.status_code, 201)
        loan_id = r.json()["id"]
        r = self.client.post(f"/api/loans/{loan_id}/return/", **h)
        self.assertEqual(r.json()["status"], "returned")
