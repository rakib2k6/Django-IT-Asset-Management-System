
from django import forms
from .models import Assignment


class AssignmentForm(forms.ModelForm):

    class Meta:
        model = Assignment

        fields = [
            "employee",
            "asset",
            "assigned_date",
            "notes",
        ]

        widgets = {
            "employee": forms.Select(attrs={
                "class": "form-select",
            }),

            "asset": forms.Select(attrs={
                "class": "form-select",
            }),

            "assigned_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),

            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter assignment notes",
            }),
        }

    def clean(self):
        cleaned_data = super().clean()

        asset = cleaned_data.get("asset")
        assigned_date = cleaned_data.get("assigned_date")

        if asset:
            active_assignment = (
                Assignment.objects.filter(
                    asset=asset,
                    return_date__isnull=True
                )
                .exclude(pk=self.instance.pk)
                .exists()
            )

            if active_assignment:
                self.add_error(
                    "asset",
                    "This asset is already assigned to another employee."
                )

        return cleaned_data
