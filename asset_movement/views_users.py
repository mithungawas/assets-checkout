from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect, render

from .decorators import admin_required
from .forms_user import UserCreateForm, UserUpdateForm

User = get_user_model()


def _user_role_label(user):
    if user.is_superuser:
        return "Super Admin"
    if user.groups.filter(name="Admin").exists():
        return "Admin"
    if user.groups.filter(name="Operator").exists():
        return "Operator"
    return "Unassigned"


@admin_required
def user_list(request):
    users = User.objects.all().prefetch_related("groups").order_by("username")
    rows = []
    for user in users:
        rows.append(
            {
                "user": user,
                "role": _user_role_label(user),
            }
        )
    return render(request, "asset_movement/users_list.html", {"rows": rows})


@admin_required
def user_create(request):
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(request, f"User '{user.username}' created.")
        return redirect("asset_movement:user_list")
    return render(request, "asset_movement/user_form.html", {"form": form, "mode": "Create"})


@admin_required
def user_update(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    form = UserUpdateForm(request.POST or None, instance=user)
    if request.method == "POST" and form.is_valid():
        updated_user = form.save()
        messages.success(request, f"User '{updated_user.username}' updated.")
        return redirect("asset_movement:user_list")
    return render(
        request,
        "asset_movement/user_form.html",
        {"form": form, "mode": "Update", "target_user": user},
    )


@admin_required
def user_delete(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    if request.user.pk == user.pk:
        messages.error(request, "You cannot delete your own login while signed in.")
        return redirect("asset_movement:user_list")

    if request.method == "POST":
        username = user.username
        user.delete()
        messages.success(request, f"User '{username}' deleted.")
        return redirect("asset_movement:user_list")

    return render(
        request,
        "asset_movement/user_confirm_delete.html",
        {"target_user": user},
    )
