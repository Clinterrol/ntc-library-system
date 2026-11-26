from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import RegisterForm
from .models import Book, BorrowRecord, Category
from .services import LoanError, borrow_book, return_book


def book_list(request):
    books = Book.objects.select_related("category")
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("category", "")
    if q:
        books = books.filter(Q(title__icontains=q) | Q(author__icontains=q) | Q(isbn__icontains=q))
    if cat:
        books = books.filter(category_id=cat)
    return render(request, "library/book_list.html", {
        "books": books, "categories": Category.objects.all(), "q": q, "selected_category": cat,
    })


def book_detail(request, pk):
    return render(request, "library/book_detail.html", {"book": get_object_or_404(Book, pk=pk)})


@login_required
@require_POST
def borrow(request, pk):
    member = getattr(request.user, "member", None)
    if member is None:
        messages.error(request, "Only registered library members can borrow books.")
        return redirect("book_detail", pk=pk)
    try:
        record = borrow_book(pk, member)
        messages.success(request, f"Borrowed. Please return it by {record.due_date:%b %d, %Y}.")
    except LoanError as e:
        messages.error(request, str(e))
    return redirect("my_loans")


@login_required
def my_loans(request):
    member = getattr(request.user, "member", None)
    records = BorrowRecord.objects.filter(member=member).select_related("book") if member else []
    return render(request, "library/my_loans.html", {"records": records, "today": timezone.localdate()})


@login_required
@require_POST
def return_loan(request, pk):
    record = get_object_or_404(BorrowRecord, pk=pk, member__user=request.user)
    try:
        return_book(record.pk)
        messages.success(request, "Book returned. Thank you!")
    except LoanError as e:
        messages.error(request, str(e))
    return redirect("my_loans")


@user_passes_test(lambda u: u.is_staff, login_url="/login/")
def overdue_list(request):
    today = timezone.localdate()
    records = BorrowRecord.objects.filter(
        returned_at__isnull=True, due_date__lt=today
    ).select_related("book", "member__user")
    return render(request, "library/overdue.html", {"records": records})


def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome! Your library account is ready.")
        return redirect("book_list")
    return render(request, "library/register.html", {"form": form})
