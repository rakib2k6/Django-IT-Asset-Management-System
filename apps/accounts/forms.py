from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import SetPasswordForm, UserChangeForm, UserCreationForm

from .models import User
from .permissions import (
    ACTION_COLUMNS,
    MODULE_PERMISSION_CONFIG,
    get_allowed_permission_keys,
    get_allowed_permissions_map,
    get_user_selected_permission_keys,
)


def _parse_active_status(value):
    return str(value).lower() in ("true", "1", "yes")


class CustomUserCreationForm(UserCreationForm):

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name")


class CustomUserChangeForm(UserChangeForm):

    class Meta:
        model = User
        fields = "__all__"


class NormalUserFormMixin(forms.ModelForm):
    """Shared profile validation and styling for Normal User create/update forms."""

    is_active = forms.TypedChoiceField(
        label="Account Status",
        choices=[
            ("True", "Active"),
            ("False", "Inactive"),
        ],
        coerce=_parse_active_status,
        initial="True",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "is_active")
        widgets = {
            "username": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter unique username",
                "autocomplete": "off",
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Enter email address",
                "autocomplete": "off",
            }),
            "first_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter first name",
            }),
            "last_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter last name",
            }),
        }

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if not username:
            raise forms.ValidationError("Username is required.")

        qs = User.objects.filter(username__iexact=username)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("A user with this username already exists.")
        return username

    def clean_email(self):
        email = User.objects.normalize_email(
            (self.cleaned_data.get("email") or "").strip()
        )
        if not email:
            raise forms.ValidationError("Email address is required.")

        qs = User.objects.filter(email__iexact=email)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("A user with this email address already exists.")
        return email

    def clean_first_name(self):
        first_name = (self.cleaned_data.get("first_name") or "").strip()
        if not first_name:
            raise forms.ValidationError("First name is required.")
        return first_name

    def clean_last_name(self):
        last_name = (self.cleaned_data.get("last_name") or "").strip()
        if not last_name:
            raise forms.ValidationError("Last name is required.")
        return last_name


class NormalUserCreateForm(NormalUserFormMixin):
    """Create a Normal User account (always forces is_superuser=False, is_staff=False)."""

    password1 = forms.CharField(
        label="Initial Password",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Enter initial password",
            "autocomplete": "new-password",
        }),
        help_text=password_validation.password_validators_help_text_html(),
    )
    password2 = forms.CharField(
        label="Confirm Password",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Confirm initial password",
            "autocomplete": "new-password",
        }),
    )

    class Meta(NormalUserFormMixin.Meta):
        fields = (
            "username",
            "email",
            "first_name",
            "last_name",
            "password1",
            "password2",
            "is_active",
        )

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("The two password fields didn't match.")
        if password2:
            # Build a temporary non-privileged user instance for similarity validation.
            temp_user = User(
                username=self.cleaned_data.get("username", ""),
                email=self.cleaned_data.get("email", ""),
                first_name=self.cleaned_data.get("first_name", ""),
                last_name=self.cleaned_data.get("last_name", ""),
            )
            password_validation.validate_password(password2, temp_user)
        return password2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_superuser = False
        user.is_staff = False
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class NormalUserUpdateForm(NormalUserFormMixin):
    """Edit Normal User profile and status without changing privileges or passwords."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.initial["is_active"] = "True" if self.instance.is_active else "False"

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_superuser = False
        user.is_staff = False
        if commit:
            user.save()
        return user


class NormalUserSetPasswordForm(SetPasswordForm):
    """Bootstrap 5 password reset form for Super Administrators."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = "New Password"
        self.fields["new_password1"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "Enter new password",
            "autocomplete": "new-password",
        })
        self.fields["new_password2"].label = "Confirm New Password"
        self.fields["new_password2"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "Confirm new password",
            "autocomplete": "new-password",
        })


class UserPermissionsForm(forms.Form):
    """Validate and assign module-level permissions for an individual Normal User."""

    permissions = forms.MultipleChoiceField(
        required=False,
        widget=forms.CheckboxSelectMultiple,
        error_messages={
            "invalid_choice": "One or more selected permissions are not allowed for Normal Users.",
        },
    )

    def __init__(self, *args, user=None, **kwargs):
        self.target_user = user
        super().__init__(*args, **kwargs)

        allowed_keys = get_allowed_permission_keys()
        self.fields["permissions"].choices = [(key, key) for key in allowed_keys]

        if user is not None and not self.is_bound:
            self.initial["permissions"] = sorted(get_user_selected_permission_keys(user))

    def clean_permissions(self):
        selected = self.cleaned_data.get("permissions", [])
        selected_set = set(selected)
        allowed_map = get_allowed_permissions_map()

        missing_from_db = [key for key in selected if key not in allowed_map]
        if missing_from_db:
            raise forms.ValidationError(
                "One or more selected permissions could not be found in the database."
            )

        action_labels = dict(ACTION_COLUMNS)
        for module in MODULE_PERMISSION_CONFIG:
            view_codename = module["actions"].get("view")
            view_key = f"{module['app_label']}.{view_codename}" if view_codename else None

            dependent_actions = [
                action_labels[action_key]
                for action_key in ("add", "edit", "delete")
                if action_key in module["actions"]
                and f"{module['app_label']}.{module['actions'][action_key]}" in selected_set
            ]

            if dependent_actions and view_key not in selected_set:
                raise forms.ValidationError(
                    f"{module['label']}: View permission is required when granting "
                    f"{', '.join(dependent_actions)} access."
                )

        return selected

    def save(self, user=None):
        target = user or self.target_user
        if target is None:
            raise ValueError("A target user is required to save permissions.")
        if target.is_superuser:
            raise ValueError("Superuser permissions cannot be edited here.")

        allowed_map = get_allowed_permissions_map()
        selected_objects = [
            allowed_map[key] for key in self.cleaned_data.get("permissions", [])
        ]
        target.user_permissions.set(selected_objects)
        return target
