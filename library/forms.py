from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Member


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=50)
    last_name = forms.CharField(max_length=50)
    student_id = forms.CharField(max_length=20)
    phone = forms.CharField(max_length=20, required=False)

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "student_id", "phone")

    def clean_student_id(self):
        sid = self.cleaned_data["student_id"].strip()
        if Member.objects.filter(student_id=sid).exists():
            raise forms.ValidationError("This student ID is already registered.")
        return sid

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            Member.objects.create(
                user=user,
                student_id=self.cleaned_data["student_id"],
                phone=self.cleaned_data["phone"],
            )
        return user
