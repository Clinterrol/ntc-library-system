"""Business rules for borrowing and returning.

Kept out of the views so the web pages AND the API (used by Tkinter)
share exactly the same rules.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import LOAN_DAYS, Book, BorrowRecord

MAX_ACTIVE_LOANS = 3


class LoanError(Exception):
    """Raised when a borrow/return request breaks a library rule."""


@transaction.atomic
def borrow_book(book_id, member):
    book = Book.objects.select_for_update().get(pk=book_id)
    if book.copies_available < 1:
        raise LoanError("No copies of this book are available.")
    active = BorrowRecord.objects.filter(member=member, returned_at__isnull=True)
    if active.filter(book=book).exists():
        raise LoanError("This member already has this book.")
    if active.count() >= MAX_ACTIVE_LOANS:
        raise LoanError(f"Limit reached: a member may borrow {MAX_ACTIVE_LOANS} books at a time.")
    book.copies_available -= 1
    book.save(update_fields=["copies_available"])
    return BorrowRecord.objects.create(
        book=book, member=member, due_date=timezone.localdate() + timedelta(days=LOAN_DAYS)
    )


@transaction.atomic
def return_book(record_id):
    record = BorrowRecord.objects.select_for_update().select_related("book").get(pk=record_id)
    if record.is_returned:
        raise LoanError("This book was already returned.")
    record.mark_returned()
    return record
