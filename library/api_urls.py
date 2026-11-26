from django.urls import path

from . import api

urlpatterns = [
    path("login/", api.login_api),
    path("stats/", api.stats),
    path("categories/", api.categories),
    path("books/", api.books),
    path("books/<int:pk>/", api.book_detail),
    path("members/", api.members),
    path("loans/", api.loans),
    path("loans/<int:pk>/return/", api.loan_return),
]
