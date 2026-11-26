from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.book_list, name="book_list"),
    path("books/<int:pk>/", views.book_detail, name="book_detail"),
    path("books/<int:pk>/borrow/", views.borrow, name="borrow"),
    path("my-loans/", views.my_loans, name="my_loans"),
    path("loans/<int:pk>/return/", views.return_loan, name="return_loan"),
    path("overdue/", views.overdue_list, name="overdue_list"),
    path("register/", views.register, name="register"),
    path("login/", auth_views.LoginView.as_view(template_name="library/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
