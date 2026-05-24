from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password

from .decorators import ADMIN_GROUP_NAME, OPERATOR_GROUP_NAME

User = get_user_model()


ROLE_CHOICES = (
    ("operator", "Operator"),
    ("admin", "Admin"),
    ("superuser", "Super Admin"),
)


class UserBaseForm(forms.ModelForm):
    role = forms.ChoiceField(choices=ROLE_CHOICES, initial="operator")

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "is_active")

    def _apply_role(self, user, role_value):
        admin_group, _ = Group.objects.get_or_create(name=ADMIN_GROUP_NAME)
        operator_group, _ = Group.objects.get_or_create(name=OPERATOR_GROUP_NAME)
        user.groups.clear()
        user.is_staff = False
        user.is_superuser = False

        if role_value == "superuser":
            user.is_staff = True
            user.is_superuser = True
            user.groups.add(admin_group)
        elif role_value == "admin":
            user.is_staff = True
            user.groups.add(admin_group)
        else:
            user.groups.add(operator_group)

    def _current_role(self, user):
        if user.is_superuser:
            return "superuser"
        if user.groups.filter(name=ADMIN_GROUP_NAME).exists():
            return "admin"
        return "operator"


class UserCreateForm(UserBaseForm):
    password1 = forms.CharField(widget=forms.PasswordInput, label="Password")
    password2 = forms.CharField(widget=forms.PasswordInput, label="Confirm Password")

    class Meta(UserBaseForm.Meta):
        fields = UserBaseForm.Meta.fields

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Passwords do not match.")
        if password1:
            validate_password(password1)
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
            self._apply_role(user, self.cleaned_data["role"])
            user.save()
            self.save_m2m()
        return user


class UserUpdateForm(UserBaseForm):
    password1 = forms.CharField(
        widget=forms.PasswordInput,
        label="New Password",
        required=False,
    )
    password2 = forms.CharField(
        widget=forms.PasswordInput,
        label="Confirm New Password",
        required=False,
    )

    class Meta(UserBaseForm.Meta):
        fields = UserBaseForm.Meta.fields

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["role"].initial = self._current_role(self.instance)

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")
        if password1 or password2:
            if password1 != password2:
                self.add_error("password2", "Passwords do not match.")
            else:
                validate_password(password1, user=self.instance)
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        password1 = self.cleaned_data.get("password1")
        if password1:
            user.set_password(password1)
        if commit:
            user.save()
            self._apply_role(user, self.cleaned_data["role"])
            user.save()
            self.save_m2m()
        return user
