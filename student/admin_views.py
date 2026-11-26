import csv

from django import forms
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LogoutView
from django.db.models import Q
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect, render

from attendance.models import Attendance
from .models import StudentModel


class StudentFilterForm(forms.Form):
    search = forms.CharField(required=False, label="Search")
    batch_id = forms.ChoiceField(required=False, label="Batch")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        batches = StudentModel.objects.order_by("batch_id").values_list(
            "batch_id", flat=True
        ).distinct()
        self.fields["batch_id"].choices = [("", "All batches")] + [
            (batch_id, batch_id) for batch_id in batches
        ]


class AttendanceFilterForm(StudentFilterForm):
    date = forms.DateField(
        required=False,
        label="Date",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    status = forms.ChoiceField(
        required=False,
        label="Status",
        choices=[("", "All statuses")] + list(Attendance.STATUS_CHOICES),
    )


def admin_login(request):
    if request.user.is_authenticated and request.user.is_superuser:
        return redirect("admin-students")

    form = AuthenticationForm(
        request=request,
        data=request.POST if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        if not user.is_superuser:
            form.add_error(None, "Only superuser accounts can access the admin portal.")
        else:
            login(request, user)
            return redirect("admin-students")

    return render(request, "admin_portal/login.html", {"form": form})


class AdminLogoutView(LogoutView):
    next_page = "admin-login"


superuser_required = user_passes_test(
    lambda user: user.is_active and user.is_superuser,
    login_url="admin-login",
)


@superuser_required
def student_list(request):
    form = StudentFilterForm(request.GET)
    students = StudentModel.objects.order_by("full_name", "id")
    if form.is_valid():
        search = form.cleaned_data["search"].strip()
        if search:
            matching_user_ids = get_user_model().objects.filter(
                username__icontains=search
            ).values("id")
            students = students.filter(
                Q(full_name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
                | Q(id__in=matching_user_ids)
            )
        if form.cleaned_data["batch_id"]:
            students = students.filter(batch_id=form.cleaned_data["batch_id"])
    else:
        students = students.none()
    students = list(students)
    usernames = dict(
        get_user_model()
        .objects.filter(pk__in=[student.id for student in students])
        .values_list("pk", "username")
    )
    for student in students:
        student.username = usernames.get(student.id, "")

    return render(
        request,
        "admin_portal/students.html",
        {"form": form, "students": students},
    )


def filtered_attendance(form):
    records = Attendance.objects.select_related("student")
    if not form.is_valid():
        return records.none()

    search = form.cleaned_data["search"].strip()
    if search:
        matching_student_ids = StudentModel.objects.filter(
            Q(full_name__icontains=search)
            | Q(email__icontains=search)
            | Q(phone__icontains=search)
        ).values("id")
        records = records.filter(
            Q(student_full_name__icontains=search)
            | Q(student__username__icontains=search)
            | Q(student__first_name__icontains=search)
            | Q(student__last_name__icontains=search)
            | Q(student__email__icontains=search)
            | Q(student_id__in=matching_student_ids)
        )

    batch_id = form.cleaned_data["batch_id"]
    if batch_id:
        student_ids = StudentModel.objects.filter(batch_id=batch_id).values("id")
        records = records.filter(student_id__in=student_ids)

    if form.cleaned_data["date"]:
        records = records.filter(date=form.cleaned_data["date"])
    if form.cleaned_data["status"]:
        records = records.filter(status=form.cleaned_data["status"])
    return records


def add_batch_ids(records):
    student_ids = {record.student_id for record in records}
    batches = dict(
        StudentModel.objects.filter(id__in=student_ids).values_list("id", "batch_id")
    )
    for record in records:
        record.batch_id = batches.get(record.student_id, "")


@superuser_required
def attendance_list(request):
    form = AttendanceFilterForm(request.GET)
    records = list(filtered_attendance(form))
    add_batch_ids(records)
    return render(
        request,
        "admin_portal/attendance.html",
        {"form": form, "attendance_records": records},
    )


@superuser_required
def export_attendance(request):
    form = AttendanceFilterForm(request.GET)
    if not form.is_valid():
        return HttpResponseBadRequest("Invalid attendance filters.")

    students = get_user_model().objects.filter(is_staff=False)
    search = form.cleaned_data["search"].strip()
    if search:
        matching_student_ids = StudentModel.objects.filter(
            Q(full_name__icontains=search)
            | Q(email__icontains=search)
            | Q(phone__icontains=search)
        ).values("id")
        students = students.filter(
            Q(username__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
            | Q(id__in=matching_student_ids)
        )

    batch_id = form.cleaned_data["batch_id"]
    if batch_id:
        student_ids = StudentModel.objects.filter(batch_id=batch_id).values("id")
        students = students.filter(id__in=student_ids)

    student_ids = students.values("id")
    records_queryset = filtered_attendance(form).filter(student_id__in=student_ids)
    records = list(records_queryset.order_by("date", "time"))
    dates = list(
        records_queryset.order_by()
        .values_list("date", flat=True)
        .distinct()
        .order_by("date")
    )
    students = list(students.order_by("first_name", "last_name", "username"))
    batches = dict(
        StudentModel.objects.filter(
            id__in=[student.id for student in students]
        ).values_list("id", "batch_id")
    )
    status_codes = {"PRESENT": "P", "ABSENT": "A", "LATE": "L"}
    attendance_by_student_and_date = {
        (record.student_id, record.date): status_codes[record.status]
        for record in records
    }

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="attendance.csv"'
    writer = csv.writer(response)
    writer.writerow(
        ["S No", "Learner Name", "Batch ID", *[date.isoformat() for date in dates]]
    )
    for serial_number, student in enumerate(students, start=1):
        full_name = student.get_full_name().strip() or student.username
        writer.writerow(
            [
                serial_number,
                full_name,
                batches.get(student.id, ""),
                *[
                    attendance_by_student_and_date.get((student.id, date), "")
                    for date in dates
                ],
            ]
        )
    return response
