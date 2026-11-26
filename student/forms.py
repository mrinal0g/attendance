from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.password_validation import validate_password
from django import forms
from django.core.exceptions import ValidationError
from .models import StudentModel


class StudentPasswordResetForm(forms.Form):
    username = forms.CharField(max_length=150)
    email = forms.EmailField()
    new_password1 = forms.CharField(
        label="New password",
        strip=False,
        widget=forms.PasswordInput,
    )
    new_password2 = forms.CharField(
        label="Confirm new password",
        strip=False,
        widget=forms.PasswordInput,
    )

    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get("username")
        email = cleaned_data.get("email")
        password1 = cleaned_data.get("new_password1")
        password2 = cleaned_data.get("new_password2")

        self.user = None
        if username and email:
            self.user = (
                get_user_model()
                .objects.filter(
                    username=username,
                    email__iexact=email,
                    is_active=True,
                    is_staff=False,
                    is_superuser=False,
                    pk__in=StudentModel.objects.filter(
                        email__iexact=email
                    ).values("id"),
                )
                .first()
            )
            if self.user is None:
                raise forms.ValidationError(
                    "The username and registered email do not match a student account."
                )

        if password1 and password2 and password1 != password2:
            self.add_error("new_password2", "The passwords do not match.")

        if password1 and self.user:
            try:
                validate_password(password1, self.user)
            except ValidationError as error:
                self.add_error("new_password1", error)

        return cleaned_data

    def save(self):
        if not self.is_valid() or self.user is None:
            raise ValueError("Cannot reset a password with invalid form data.")

        self.user.set_password(self.cleaned_data["new_password1"])
        self.user.save(update_fields=["password"])
        return self.user


class RegistrationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("first_name", "last_name", "username", "email")

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    phone = forms.CharField(max_length=10)
    batch_id = forms.ChoiceField(
        choices=(
            ("FSD_Batch_64", "FSD_Batch_64"),
            ("FSD_Batch_63", "FSD_Batch_63"),
            ("FSD_Batch_62", "FSD_Batch_62"),
            ("FSD_Batch_61", "FSD_Batch_61"),
            ("FSD_Batch_60", "FSD_Batch_60"),
            ("FSD_Batch_59", "FSD_Batch_59"),
            ("FSD_Batch_58", "FSD_Batch_58"),
        )
    )

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        if StudentModel.objects.filter(phone=phone).exists():
            raise forms.ValidationError("A student with this phone number already exists.")
        return phone
