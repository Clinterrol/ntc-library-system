from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from library.models import Book, Category, Member


class Command(BaseCommand):
    help = "Create demo data: staff account, a member, categories and books."

    def handle(self, *args, **options):
        if not User.objects.filter(username="librarian").exists():
            User.objects.create_user("librarian", password="admin12345", is_staff=True,
                                     is_superuser=True, first_name="Lena", last_name="Librarian")
        if not User.objects.filter(username="student1").exists():
            u = User.objects.create_user("student1", password="student12345",
                                         first_name="Juan", last_name="Dela Cruz")
            Member.objects.create(user=u, student_id="2024-0001", phone="09171234567")
        data = {
            "Programming": [("Python Crash Course", "Eric Matthes", "9781593279288", 3),
                            ("Fluent Python", "Luciano Ramalho", "9781492056355", 2)],
            "Networking": [("Computer Networking: A Top-Down Approach", "Kurose & Ross", "9780133594140", 2)],
            "Fiction": [("Noli Me Tangere", "Jose Rizal", "9789715500517", 4)],
        }
        for cat_name, books in data.items():
            cat, _ = Category.objects.get_or_create(name=cat_name)
            for title, author, isbn, copies in books:
                Book.objects.get_or_create(isbn=isbn, defaults={
                    "title": title, "author": author, "category": cat,
                    "copies_total": copies, "copies_available": copies})
        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Staff: librarian / admin12345   Member: student1 / student12345"))
