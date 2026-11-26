from django.contrib import admin

from .models import Book, BorrowRecord, Category, Member


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "category", "copies_available", "copies_total"]
    search_fields = ["title", "author", "isbn"]
    list_filter = ["category"]


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ["user", "student_id", "phone"]
    search_fields = ["student_id", "user__username"]


@admin.register(BorrowRecord)
class BorrowRecordAdmin(admin.ModelAdmin):
    list_display = ["book", "member", "borrowed_at", "due_date", "returned_at"]
    list_filter = ["due_date", "returned_at"]
