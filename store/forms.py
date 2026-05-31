from django import forms
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.models import Group, User

from .models import TeacherProfile, GRADE_LEVEL_CHOICES, HALL_CHOICES


class TeacherRegistrationForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Create a teacher password"
        })
    )

    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Confirm teacher password"
        })
    )

    grade_level = forms.ChoiceField(
        choices=[("", "Select grade level")] + GRADE_LEVEL_CHOICES,
        widget=forms.Select(attrs={
            "class": "form-control"
        })
    )

    hall = forms.ChoiceField(
        choices=[("", "Select hallway")] + HALL_CHOICES,
        widget=forms.Select(attrs={
            "class": "form-control"
        })
    )

    class Meta:
        model = TeacherProfile
        fields = [
            "last_name",
            "email",
            "grade_level",
            "hall",
            "homeroom_name",
            "roster_count",
        ]

        widgets = {
            "last_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Teacher last name"
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Teacher email"
            }),
            "grade_level": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Example: 6th, 7th, 8th"
            }),
            "hall": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Example: Blue Hall"
            }),
            "homeroom_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Example: Oliver Homeroom"
            }),
            "roster_count": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Number of students"
            }),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()

        if User.objects.filter(username=email).exists():
            raise forms.ValidationError("A login account with this email already exists.")

        return email

    def clean(self):
        cleaned_data = super().clean()

        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if password and confirm_password and password != confirm_password:
            raise forms.ValidationError("Passwords do not match.")

        return cleaned_data

    def save(self, commit=True):
        teacher = super().save(commit=False)

        email = self.cleaned_data["email"].lower().strip()
        password = self.cleaned_data["password"]

        teacher_user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name="",
            last_name=teacher.last_name
        )

        teacher_group, _ = Group.objects.get_or_create(name="Teachers")
        teacher_user.groups.add(teacher_group)

        teacher.user = teacher_user

        if commit:
            teacher.save()

        return teacher
    

class TeacherPasswordResetForm(PasswordResetForm):
    """
    Allows password reset only for users connected to a TeacherProfile.
    Students do not have email-based reset access.
    """

    def get_users(self, email):
        active_users = User.objects.filter(
            email__iexact=email,
            is_active=True,
            teacher_profile__isnull=False,
        )

        return (
            user for user in active_users
            if user.has_usable_password()
        )