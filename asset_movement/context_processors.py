from .decorators import is_admin_user, is_operator_user


def role_flags(request):
    user = getattr(request, "user", None)
    return {
        "is_admin_user": is_admin_user(user) if user else False,
        "is_operator_user": is_operator_user(user) if user else False,
    }
