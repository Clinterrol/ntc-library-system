from datetime import timedelta

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

LOAN_DAYS = 7


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=150)
    isbn = models.CharField(max_length=13, unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="books")
    copies_total = models.PositiveIntegerField(default=1)
    copies_available = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return f"{self.title} by {self.author}"

    @property
    def is_available(self):
        return self.copies_available > 0


class Member(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="member")
    student_id = models.CharField(max_length=20, unique=True)
    phone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.student_id})"


class BorrowRecord(models.Model):
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="records")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="records")
    borrowed_at = models.DateTimeField(auto_now_add=True)
    due_date = models.DateField()
    returned_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-borrowed_at"]

    def __str__(self):
        return f"{self.book.title} -> {self.member}"

    def save(self, *args, **kwargs):
        if not self.due_date:
            self.due_date = timezone.localdate() + timedelta(days=LOAN_DAYS)
        super().save(*args, **kwargs)

    @property
    def is_returned(self):
        return self.returned_at is not None

    @property
    def is_overdue(self):
        return not self.is_returned and timezone.localdate() > self.due_date

    def mark_returned(self):
        """Close the loan and put the copy back on the shelf."""
        if self.is_returned:
            return
        self.returned_at = timezone.now()
        self.save()
        self.book.copies_available += 1
        self.book.save()
