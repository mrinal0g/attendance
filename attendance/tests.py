import csv

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Attendance
from student.models import StudentModel


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class MarkAttendanceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="student1",
            first_name="Asha",
            last_name="Sharma",
            password="safe-password",
        )

    def test_marks_attendance_from_the_django_form(self):
        self.client.force_login(self.user)
        response = self.client.post(
            "/attendance/student1/",
            {"date": "2000-01-01", "status": "PRESENT"},
        )

        self.assertRedirects(
            response, "/attendance/student1/", fetch_redirect_response=False
        )
        self.assertEqual(Attendance.objects.count(), 1)
        attendance = Attendance.objects.get()
        self.assertEqual(attendance.student, self.user)
        self.assertEqual(attendance.student_full_name, "Asha Sharma")
        self.assertEqual(attendance.date, timezone.localdate())

    def test_cannot_store_the_same_student_twice_for_one_date(self):
        Attendance.objects.create(student=self.user, date=timezone.localdate())

        with self.assertRaises(IntegrityError), transaction.atomic():
            Attendance.objects.create(student=self.user, date=timezone.localdate())

    def test_admin_csv_export_pivots_students_and_dates(self):
        admin_user = get_user_model().objects.create_superuser(
            username="admin", email="admin@example.com", password="safe-password"
        )
        Attendance.objects.create(
            student=self.user, date=timezone.localdate(), status="PRESENT"
        )
        self.client.force_login(admin_user)

        response = self.client.get("/admin/attendance/attendance/export-csv/")

        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(response.content.decode().splitlines()))
        self.assertEqual(
            rows[0][:4],
            ["S No", "Learner Name", "Batch ID", timezone.localdate().isoformat()],
        )
        self.assertEqual(rows[1][:4], ["1", "Asha Sharma", "", "P"])

    def test_admin_csv_export_can_filter_by_batch_id(self):
        other_user = get_user_model().objects.create_user(
            username="student2",
            first_name="Bina",
            last_name="Patel",
            password="safe-password",
        )
        StudentModel.objects.create(
            id=self.user.id,
            full_name="Asha Sharma",
            email="asha@example.com",
            batch_id="batch-a",
        )
        StudentModel.objects.create(
            id=other_user.id,
            full_name="Bina Patel",
            email="bina@example.com",
            batch_id="batch-b",
        )
        first_date = timezone.localdate()
        second_date = first_date + timezone.timedelta(days=1)
        Attendance.objects.create(
            student=self.user, date=first_date, status="PRESENT"
        )
        Attendance.objects.create(
            student=other_user, date=second_date, status="ABSENT"
        )
        admin_user = get_user_model().objects.create_superuser(
            username="admin", email="admin@example.com", password="safe-password"
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            "/admin/attendance/attendance/export-csv/?batch_id=batch-a"
        )

        rows = list(csv.reader(response.content.decode().splitlines()))
        self.assertEqual(
            rows[0], ["S No", "Learner Name", "Batch ID", first_date.isoformat()]
        )
        self.assertEqual(rows[1], ["1", "Asha Sharma", "batch-a", "P"])

    def test_admin_portal_rejects_student_login_and_protects_student_data(self):
        response = self.client.post(
            reverse("admin-login"),
            {"username": "student1", "password": "safe-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertContains(response, "Only superuser accounts")
        self.assertEqual(self.client.get(reverse("admin-students")).status_code, 302)

    def test_superuser_can_log_in_to_the_admin_portal(self):
        admin_user = get_user_model().objects.create_superuser(
            username="admin", email="admin@example.com", password="safe-password"
        )

        response = self.client.post(
            reverse("admin-login"),
            {"username": "admin", "password": "safe-password"},
        )

        self.assertRedirects(
            response, reverse("admin-students"), fetch_redirect_response=False
        )
        self.assertTrue(response.wsgi_request.user.is_superuser)
        self.assertEqual(self.client.get(reverse("admin-attendance")).status_code, 200)

    def test_admin_portal_filters_student_details_by_search_and_batch(self):
        StudentModel.objects.create(
            id=self.user.id,
            full_name="Asha Sharma",
            email="asha@example.com",
            phone="1111111111",
            batch_id="batch-a",
        )
        other_user = get_user_model().objects.create_user(
            username="student2",
            first_name="Bina",
            last_name="Patel",
            password="safe-password",
        )
        StudentModel.objects.create(
            id=other_user.id,
            full_name="Bina Patel",
            email="bina@example.com",
            phone="2222222222",
            batch_id="batch-b",
        )
        admin_user = get_user_model().objects.create_superuser(
            username="admin", email="admin@example.com", password="safe-password"
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            reverse("admin-students"), {"search": "asha", "batch_id": "batch-a"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Asha Sharma")
        self.assertContains(response, "student1")
        self.assertNotContains(response, "Bina Patel")

    def test_admin_attendance_filters_and_export_include_batch_id(self):
        student_record = StudentModel.objects.create(
            id=self.user.id,
            full_name="Asha Sharma",
            email="asha@example.com",
            batch_id="batch-a",
        )
        other_user = get_user_model().objects.create_user(
            username="student2",
            first_name="Bina",
            last_name="Patel",
            email="bina@example.com",
            password="safe-password",
        )
        StudentModel.objects.create(
            id=other_user.id,
            full_name="Bina Patel",
            email="bina@example.com",
            batch_id="batch-b",
        )
        attendance_date = timezone.localdate()
        second_date = attendance_date + timezone.timedelta(days=1)
        Attendance.objects.create(
            student=self.user, date=attendance_date, status="PRESENT"
        )
        Attendance.objects.create(
            student=self.user, date=second_date, status="LATE"
        )
        Attendance.objects.create(
            student=other_user,
            date=attendance_date,
            status="ABSENT",
        )
        admin_user = get_user_model().objects.create_superuser(
            username="admin", email="admin@example.com", password="safe-password"
        )
        self.client.force_login(admin_user)
        filters = {
            "batch_id": student_record.batch_id,
            "date": attendance_date.isoformat(),
            "status": "PRESENT",
        }

        response = self.client.get(reverse("admin-attendance"), filters)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Asha Sharma")
        self.assertNotContains(response, "Bina Patel")

        filtered_export = self.client.get(reverse("admin-attendance-export"), filters)
        filtered_rows = list(csv.reader(filtered_export.content.decode().splitlines()))
        self.assertEqual(
            filtered_rows[0],
            ["S No", "Learner Name", "Batch ID", attendance_date.isoformat()],
        )
        self.assertEqual(filtered_rows[1], ["1", "Asha Sharma", "batch-a", "P"])

        matrix_export = self.client.get(
            reverse("admin-attendance-export"), {"batch_id": "batch-a"}
        )
        matrix_rows = list(csv.reader(matrix_export.content.decode().splitlines()))
        self.assertEqual(
            matrix_rows[0],
            [
                "S No",
                "Learner Name",
                "Batch ID",
                attendance_date.isoformat(),
                second_date.isoformat(),
            ],
        )
        self.assertEqual(
            matrix_rows[1], ["1", "Asha Sharma", "batch-a", "P", "L"]
        )

    def test_builtin_admin_rejects_staff_who_are_not_superusers(self):
        staff_user = get_user_model().objects.create_user(
            username="staff",
            password="safe-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])
