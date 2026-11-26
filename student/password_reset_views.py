from django.shortcuts import render
from django.views import View


from .forms import StudentPasswordResetForm


class StudentPasswordResetView(View):
    template_name = "student_password_reset_form.html"

    def get(self, request):
        return render(
            request,
            self.template_name,
            {"form": StudentPasswordResetForm()},
        )

    def post(self, request):
        form = StudentPasswordResetForm(request.POST)
        if form.is_valid():
            form.save()
            return render(
                request,
                self.template_name,
                {"form": StudentPasswordResetForm(), "success": True},
            )

        return render(request, self.template_name, {"form": form})
