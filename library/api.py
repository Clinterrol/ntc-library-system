"""JSON API consumed by the Tkinter admin dashboard.

Auth flow: POST /api/login/ with staff username+password -> signed token.
Every other endpoint needs the header  Authorization: Bearer <token>.
"""
import json
from functools import wraps

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core import signing
from django.db.models import ProtectedError
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .models import Book, BorrowRecord, Category, Member
from .services import LoanError, borrow_book, return_book

SALT = "library-api-token"
TOKEN_MAX_AGE = 8 * 60 * 60  # 8 hours


def err(message, status=400):
    return JsonResponse({"error": message}, status=status)


def body(request):
    try:
        return json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return {}


def staff_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return err("Missing token.", 401)
        try:
            data = signing.loads(header[7:], salt=SALT, max_age=TOKEN_MAX_AGE)
            request.api_user = User.objects.get(pk=data["uid"], is_staff=True)
        except (signing.BadSignature, User.DoesNotExist):
            return err("Invalid or expired token. Please log in again.", 401)
        return view(request, *args, **kwargs)
    return csrf_exempt(wrapper)  # token auth, not cookies, so CSRF does not apply


# ---------- serializers ----------
def book_dict(b):
    return {"id": b.id, "title": b.title, "author": b.author, "isbn": b.isbn,
            "category_id": b.category_id, "category": b.category.name,
            "copies_total": b.copies_total, "copies_available": b.copies_available}


def loan_dict(r):
    if r.is_returned:
        status = "returned"
    elif r.is_overdue:
        status = "overdue"
    else:
        status = "active"
    return {"id": r.id, "book_id": r.book_id, "book": r.book.title,
            "member": str(r.member), "student_id": r.member.student_id,
            "borrowed_at": r.borrowed_at.strftime("%Y-%m-%d"),
            "due_date": r.due_date.isoformat(),
            "returned_at": r.returned_at.strftime("%Y-%m-%d") if r.returned_at else "",
            "status": status}


# ---------- endpoints ----------
@csrf_exempt
def login_api(request):
    if request.method != "POST":
        return err("POST only.", 405)
    data = body(request)
    user = authenticate(username=data.get("username"), password=data.get("password"))
    if user is None or not user.is_staff:
        return err("Invalid credentials, or this account is not staff.", 401)
    token = signing.dumps({"uid": user.pk}, salt=SALT)
    return JsonResponse({"token": token, "username": user.username})


@staff_required
def stats(request):
    today = timezone.localdate()
    active = BorrowRecord.objects.filter(returned_at__isnull=True)
    return JsonResponse({
        "titles": Book.objects.count(),
        "copies_available": sum(Book.objects.values_list("copies_available", flat=True)),
        "members": Member.objects.count(),
        "active_loans": active.count(),
        "overdue_loans": active.filter(due_date__lt=today).count(),
    })


@staff_required
def categories(request):
    return JsonResponse({"results": list(Category.objects.values("id", "name"))})


def _apply_book_data(book, data):
    """Validate and copy incoming JSON onto a Book. Returns an error string or None."""
    for field in ("title", "author", "isbn"):
        if not str(data.get(field, "")).strip():
            return f"{field} is required."
    try:
        category = Category.objects.get(pk=data.get("category_id"))
        total = int(data.get("copies_total"))
    except (Category.DoesNotExist, TypeError, ValueError):
        return "Valid category_id and copies_total are required."
    if total < 1:
        return "copies_total must be at least 1."
    isbn = data["isbn"].strip()
    if Book.objects.filter(isbn=isbn).exclude(pk=book.pk).exists():
        return "Another book already uses this ISBN."
    if book.pk:  # editing: keep borrowed copies consistent
        available = book.copies_available + (total - book.copies_total)
        if available < 0:
            return "copies_total is lower than the number of copies currently borrowed."
        book.copies_available = available
    else:
        book.copies_available = total
    book.title, book.author, book.isbn = data["title"].strip(), data["author"].strip(), isbn
    book.category, book.copies_total = category, total
    return None


@staff_required
def books(request):
    if request.method == "GET":
        qs = Book.objects.select_related("category")
        return JsonResponse({"results": [book_dict(b) for b in qs]})
    if request.method == "POST":
        book = Book()
        problem = _apply_book_data(book, body(request))
        if problem:
            return err(problem)
        book.save()
        return JsonResponse(book_dict(book), status=201)
    return err("Method not allowed.", 405)


@staff_required
def book_detail(request, pk):
    try:
        book = Book.objects.select_related("category").get(pk=pk)
    except Book.DoesNotExist:
        return err("Book not found.", 404)
    if request.method == "GET":
        return JsonResponse(book_dict(book))
    if request.method == "PUT":
        problem = _apply_book_data(book, body(request))
        if problem:
            return err(problem)
        book.save()
        return JsonResponse(book_dict(book))
    if request.method == "DELETE":
        try:
            book.delete()
        except ProtectedError:
            return err("This book has borrow history and cannot be deleted.", 409)
        return JsonResponse({"deleted": True})
    return err("Method not allowed.", 405)


@staff_required
def members(request):
    out = []
    for m in Member.objects.select_related("user"):
        out.append({"id": m.id, "student_id": m.student_id, "username": m.user.username,
                    "name": m.user.get_full_name(), "phone": m.phone,
                    "active_loans": m.records.filter(returned_at__isnull=True).count()})
    return JsonResponse({"results": out})


@staff_required
def loans(request):
    if request.method == "GET":
        qs = BorrowRecord.objects.select_related("book", "member__user")
        data = [loan_dict(r) for r in qs]
        status = request.GET.get("status", "all")
        if status != "all":
            data = [d for d in data if d["status"] == status]
        return JsonResponse({"results": data})
    if request.method == "POST":
        data = body(request)
        try:
            member = Member.objects.get(student_id=str(data.get("student_id", "")).strip())
        except Member.DoesNotExist:
            return err("No member with that student ID.", 404)
        try:
            record = borrow_book(data.get("book_id"), member)
        except Book.DoesNotExist:
            return err("Book not found.", 404)
        except LoanError as e:
            return err(str(e), 409)
        return JsonResponse(loan_dict(record), status=201)
    return err("Method not allowed.", 405)


@staff_required
def loan_return(request, pk):
    if request.method != "POST":
        return err("POST only.", 405)
    try:
        record = return_book(pk)
    except BorrowRecord.DoesNotExist:
        return err("Loan not found.", 404)
    except LoanError as e:
        return err(str(e), 409)
    return JsonResponse(loan_dict(record))
