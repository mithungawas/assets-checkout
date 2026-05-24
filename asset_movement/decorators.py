from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

ADMIN_GROUP_NAME = "Admin"
OPERATOR_GROUP_NAME = "Operator"


def is_admin_user(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name=ADMIN_GROUP_NAME).exists()
    )


def is_operator_user(user):
    return user.is_authenticated and (
        is_admin_user(user) or user.groups.filter(name=OPERATOR_GROUP_NAME).exists()
    )


def admin_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_admin_user(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return _wrapped


def operator_or_admin_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_operator_user(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return _wrapped
