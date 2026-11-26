from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import StudentModel


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class StudentPasswordResetTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.student = user_model.objects.create_user(
            username="student1",
            email="student@example.com",
            password="old-safe-password",
        )
        StudentModel.objects.create(
            id=self.student.pk,
            full_name="Student One",
            email=self.student.email,
            phone=None,
            batch_id="FSD_Batch_64",
        )
        self.admin = user_model.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="admin-safe-password",
        )
        StudentModel.objects.create(
            id=self.admin.pk,
            full_name="Admin",
            email=self.admin.email,
            phone="9123456780",
            batch_id="FSD_Batch_64",
        )

    def test_student_can_reset_password_without_sending_email(self):
        response = self.client.post(
            reverse("student-password-reset"),
            {
                "username": "student1",
                "email": "student@example.com",
                "new_password1": "A-new-secure-password-91",
                "new_password2": "A-new-secure-password-91",
            },
        )

        self.assertContains(response, "Password updated")
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password("A-new-secure-password-91"))
        self.assertEqual(mail.outbox, [])

    def test_wrong_registered_email_does_not_change_password(self):
        response = self.client.post(
            reverse("student-password-reset"),
            {
                "username": "student1",
                "email": "wrong@example.com",
                "new_password1": "A-new-secure-password-91",
                "new_password2": "A-new-secure-password-91",
            },
        )

        self.assertContains(response, "registered email do not match a student account")
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password("old-safe-password"))

    def test_admin_cannot_use_student_password_reset(self):
        response = self.client.post(
            reverse("student-password-reset"),
            {
                "username": "admin",
                "email": "admin@example.com",
                "new_password1": "A-new-secure-password-91",
                "new_password2": "A-new-secure-password-91",
            },
        )

        self.assertContains(response, "registered email do not match a student account")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password("admin-safe-password"))

    def test_password_reset_link_is_only_shown_on_student_login(self):
        student_login = self.client.get(reverse("login"))
        admin_login = self.client.get(reverse("admin-login"))

        self.assertContains(student_login, reverse("student-password-reset"))
        self.assertNotContains(admin_login, reverse("student-password-reset"))
