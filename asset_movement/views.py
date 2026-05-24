from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from .decorators import admin_required, is_admin_user, is_operator_user, operator_or_admin_required
from .forms import CheckinForm, CheckoutForm, ReportFilterForm
from .models import AssetTransaction
from .services.http_client import ServiceError
from .services.koha import KohaClient
from .services.snipeit import SnipeITClient
from .services.xlsx_export import build_report_xlsx_bytes
from .views_profiles import _student_expiry_status


@login_required
def home(request):
    if is_admin_user(request.user):
        return redirect("asset_movement:dashboard")
    if is_operator_user(request.user):
        return redirect("asset_movement:checkout")
    messages.error(request, "Your account does not have access to this system.")
    return redirect("login")


@admin_required
def dashboard(request):
    today = timezone.localdate()
    open_transactions = AssetTransaction.objects.open()
    context = {
        "open_transactions": open_transactions[:50],
        "open_count": open_transactions.count(),
        "checked_out_today": AssetTransaction.objects.filter(
            action=AssetTransaction.Action.CHECKOUT,
            checked_out_at__date=today,
        ).count(),
        "checked_in_today": AssetTransaction.objects.filter(
            action=AssetTransaction.Action.CHECKIN,
            checked_in_at__date=today,
        ).count(),
        "overdue_count": open_transactions.filter(
            checked_out_at__lt=timezone.now() - timedelta(days=1)
        ).count(),
    }
    return render(request, "asset_movement/dashboard.html", context)


def _asset_preview_payload(asset_barcode):
    snipe = SnipeITClient()
    fallback_tx = AssetTransaction.objects.filter(asset_barcode__iexact=asset_barcode).order_by("-checked_out_at").first()

    if snipe.configured:
        asset_response = snipe.get_asset_by_barcode(asset_barcode)
        asset = asset_response.data or {}
        if isinstance(asset, dict) and any(asset.get(key) for key in ("asset_tag", "name", "serial")):
            payload = {
                "asset_tag": asset.get("asset_tag", ""),
                "serial": asset.get("serial", ""),
                "name": asset.get("name", ""),
                "status": asset.get("status_label", "") if not isinstance(asset.get("status_label"), dict) else asset.get("status_label", {}).get("label", ""),
                "model": (asset.get("model") or {}).get("name", "") if isinstance(asset.get("model"), dict) else str(asset.get("model") or ""),
                "category": (asset.get("category") or {}).get("name", "") if isinstance(asset.get("category"), dict) else "",
                "location": (asset.get("location") or {}).get("name", "") if isinstance(asset.get("location"), dict) else "",
                "assigned_to": "",
                "photo_url": snipe.build_asset_photo_url(asset),
                "source": "snipeit",
            }
            assigned = asset.get("assigned_to") or {}
            payload["assigned_to"] = " ".join(
                part
                for part in [
                    (assigned.get("first_name") or assigned.get("firstname") or "").strip(),
                    (assigned.get("last_name") or assigned.get("surname") or "").strip(),
                ]
                if part
            ).strip() or assigned.get("name", "")
            return payload, None

    if fallback_tx:
        return {
            "asset_tag": fallback_tx.asset_tag_snapshot or fallback_tx.asset_barcode,
            "serial": "",
            "name": fallback_tx.asset_name_snapshot,
            "status": fallback_tx.status,
            "model": "",
            "category": "",
            "location": "",
            "assigned_to": fallback_tx.user_name_snapshot or "",
            "photo_url": "",
            "source": "local",
        }, "Snipe-IT is not configured yet, so this preview uses local transaction history only."

    return None, "No asset matched that barcode."


def _student_preview_payload(cardnumber):
    koha = KohaClient()
    fallback_tx = AssetTransaction.objects.filter(user_barcode__iexact=cardnumber).order_by("-checked_out_at").first()

    if koha.configured:
        patron = koha.get_patron_by_cardnumber(cardnumber)
        if patron and any(patron.get(key) for key in ("cardnumber", "userid", "firstname", "surname", "borrowernumber")):
            is_expired, expiry_message, expiry_date = _student_expiry_status(patron)
            payload = {
                "patron_id": patron.get("patron_id", ""),
                "cardnumber": patron.get("cardnumber", ""),
                "userid": patron.get("userid", ""),
                "name": " ".join(
                    part
                    for part in [
                        (patron.get("firstname") or "").strip(),
                        (patron.get("surname") or "").strip(),
                    ]
                    if part
                ).strip(),
                "preferred_name": patron.get("preferred_name", ""),
                "email": patron.get("email", ""),
                "phone": patron.get("phone", ""),
                "mobile": patron.get("mobile", ""),
                "address": ", ".join(
                    [
                        part
                        for part in [
                            patron.get("address", ""),
                            patron.get("address2", ""),
                            patron.get("city", ""),
                            patron.get("state", ""),
                            patron.get("postal_code", ""),
                            patron.get("country", ""),
                        ]
                        if part
                    ]
                ),
                "borrowernumber": patron.get("borrowernumber", ""),
                "photo_url": koha.get_patron_photo_data_url(patron.get("borrowernumber") or patron.get("patron_id")),
                "source": "koha",
                "is_expired": is_expired,
                "expiry_message": expiry_message,
                "expiry_date": expiry_date.strftime("%d/%m/%Y") if expiry_date else "",
            }
            return payload, expiry_message if is_expired else ""

    if fallback_tx:
        return {
            "patron_id": fallback_tx.user_source_id or "",
            "cardnumber": fallback_tx.user_barcode,
            "userid": "",
            "name": fallback_tx.user_name_snapshot,
            "preferred_name": "",
            "email": "",
            "phone": "",
            "mobile": "",
            "address": "",
            "borrowernumber": "",
            "photo_url": "",
            "source": "local",
        }, "Koha is not configured yet, so this preview uses local transaction history only."

    return None, "No patron matched that card number."


def _open_transaction_for_asset(asset_barcode):
    return (
        AssetTransaction.objects.open()
        .filter(asset_barcode__iexact=asset_barcode)
        .order_by("-checked_out_at")
        .first()
    )


def _open_transactions_for_asset(asset_barcode):
    return list(
        AssetTransaction.objects.open()
        .filter(asset_barcode__iexact=asset_barcode)
        .order_by("-checked_out_at", "-id")
    )


@operator_or_admin_required
def checkout_view(request):
    form = CheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        snipe = SnipeITClient()
        koha = KohaClient()
        asset_barcode = form.cleaned_data["asset_barcode"].strip()
        user_barcode = form.cleaned_data["user_barcode"].strip()
        operator_name = request.user.get_full_name().strip() or request.user.get_username()

        try:
            if snipe.configured:
                asset_response = snipe.get_asset_by_barcode(asset_barcode)
                asset_payload = asset_response.data or {}
            else:
                asset_payload = {
                    "id": asset_barcode,
                    "asset_tag": asset_barcode,
                    "name": asset_barcode,
                }
            if koha.configured:
                patron_payload = koha.get_patron_by_cardnumber(user_barcode)
            else:
                patron_payload = {
                    "patron_id": user_barcode,
                    "cardnumber": user_barcode,
                    "firstname": "",
                    "surname": "",
                }
        except ServiceError as exc:
            messages.error(request, f"Lookup failed: {exc}")
            return render(request, "asset_movement/checkout.html", {"form": form})

        if snipe.configured and not asset_payload:
            messages.error(request, "No Snipe-IT asset matched that barcode.")
            return render(request, "asset_movement/checkout.html", {"form": form})
        if koha.configured and not patron_payload:
            messages.error(request, "No Koha patron matched that card number.")
            return render(request, "asset_movement/checkout.html", {"form": form})

        if koha.configured:
            is_expired, expiry_message, _ = _student_expiry_status(patron_payload)
            if is_expired:
                messages.error(request, expiry_message)
                return render(request, "asset_movement/checkout.html", {"form": form})

        open_transaction = _open_transaction_for_asset(asset_barcode)
        if open_transaction:
            current_holder = open_transaction.user_name_snapshot or open_transaction.user_barcode or "another user"
            messages.error(
                request,
                f"This asset is already checked out to {current_holder}. Please check it in before checking it out again.",
            )
            return render(request, "asset_movement/checkout.html", {"form": form})

        asset_id = asset_payload.get("id")
        asset_name = asset_payload.get("name") or asset_payload.get("asset_tag") or asset_barcode
        asset_tag = asset_payload.get("asset_tag", asset_barcode)
        patron_id = patron_payload.get("patron_id", "")
        patron_name = " ".join(
            part
            for part in [
                (patron_payload.get("firstname") or "").strip(),
                (patron_payload.get("surname") or "").strip(),
            ]
            if part
        ).strip() or patron_payload.get("cardnumber", user_barcode)

        try:
            with transaction.atomic():
                AssetTransaction.objects.create(
                    asset_source_id=str(asset_id or asset_barcode),
                    asset_barcode=asset_barcode,
                    asset_name_snapshot=asset_name,
                    asset_tag_snapshot=asset_tag,
                    user_source_id=str(patron_id),
                    user_barcode=user_barcode,
                    user_name_snapshot=patron_name,
                    action=AssetTransaction.Action.CHECKOUT,
                    status=AssetTransaction.Status.OPEN,
                    operator_name=operator_name,
                    source_payload={"asset": asset_payload, "patron": patron_payload},
                )
                if snipe.configured:
                    snipe.checkout_asset(asset_id, patron_id, note="")
        except ServiceError as exc:
            messages.error(request, f"Checkout failed: {exc}")
            return render(request, "asset_movement/checkout.html", {"form": form})

        messages.success(request, f"Checkout recorded for {asset_name} to {patron_name}.")
        return redirect("asset_movement:checkout")

    return render(request, "asset_movement/checkout.html", {"form": form})


@operator_or_admin_required
def checkin_view(request):
    form = CheckinForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        snipe = SnipeITClient()
        asset_barcode = form.cleaned_data["asset_barcode"].strip()
        operator_name = request.user.get_full_name().strip() or request.user.get_username()

        open_transactions = _open_transactions_for_asset(asset_barcode)
        if not open_transactions:
            messages.error(request, "No open checkout was found for that asset barcode.")
            return render(request, "asset_movement/checkin.html", {"form": form})

        try:
            if snipe.configured and open_transactions[0].asset_source_id.isdigit():
                snipe.checkin_asset(open_transactions[0].asset_source_id, note="")
        except ServiceError as exc:
            messages.error(request, f"Snipe-IT check-in failed: {exc}")
            return render(request, "asset_movement/checkin.html", {"form": form})

        with transaction.atomic():
            for open_transaction in open_transactions:
                open_transaction.close()
                open_transaction.operator_name = operator_name
                open_transaction.save(update_fields=["checked_in_at", "status", "operator_name"])

        checked_name = open_transactions[0].asset_name_snapshot
        if len(open_transactions) > 1:
            messages.success(
                request,
                f"Check-in recorded for {checked_name}. {len(open_transactions)} open records were closed to clean up earlier duplicate entries.",
            )
        else:
            messages.success(request, f"Check-in recorded for {checked_name}.")
        return redirect("asset_movement:checkin")

    return render(request, "asset_movement/checkin.html", {"form": form})


@operator_or_admin_required
def checkout_preview(request):
    asset_barcode = (request.GET.get("asset_barcode") or "").strip()
    user_barcode = (request.GET.get("user_barcode") or "").strip()
    if not asset_barcode and not user_barcode:
        return JsonResponse({"ok": False, "message": "Scan an asset barcode and patron barcode to preview."}, status=400)

    payload = {"ok": True}
    try:
        if asset_barcode:
            asset, asset_message = _asset_preview_payload(asset_barcode)
            payload["asset"] = asset or {}
            open_transaction = _open_transaction_for_asset(asset_barcode)
            if open_transaction:
                holder_name = open_transaction.user_name_snapshot or open_transaction.user_barcode or "another user"
                asset_message = (
                    f"Already checked out to {holder_name}"
                    + (
                        f" since {timezone.localtime(open_transaction.checked_out_at).strftime('%Y-%m-%d %H:%M')}"
                        if open_transaction.checked_out_at
                        else ""
                    )
                )
                payload["open_transaction"] = {
                    "user_name_snapshot": open_transaction.user_name_snapshot,
                    "user_barcode": open_transaction.user_barcode,
                    "checked_out_at": open_transaction.checked_out_at.isoformat() if open_transaction.checked_out_at else "",
                }
            if asset_message:
                payload["asset_message"] = asset_message
        if user_barcode:
            student, student_message = _student_preview_payload(user_barcode)
            payload["student"] = student or {}
            if student_message:
                payload["student_message"] = student_message
    except ServiceError as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)
    return JsonResponse(payload)


@operator_or_admin_required
def checkin_preview(request):
    asset_barcode = (request.GET.get("asset_barcode") or "").strip()
    if not asset_barcode:
        return JsonResponse({"ok": False, "message": "Scan an asset barcode to preview."}, status=400)

    payload = {"ok": True}
    try:
        asset, asset_message = _asset_preview_payload(asset_barcode)
        payload["asset"] = asset or {}
        if asset_message:
            payload["asset_message"] = asset_message

        open_transaction = (
            AssetTransaction.objects.open()
            .filter(asset_barcode__iexact=asset_barcode)
            .order_by("-checked_out_at")
            .first()
        )
        if open_transaction and open_transaction.user_barcode:
            holder, holder_message = _student_preview_payload(open_transaction.user_barcode)
            payload["holder"] = holder or {}
            if holder_message:
                payload["holder_message"] = holder_message
            payload["open_transaction"] = {
                "user_name_snapshot": open_transaction.user_name_snapshot,
                "checked_out_at": open_transaction.checked_out_at.isoformat() if open_transaction.checked_out_at else "",
            }
        else:
            payload["holder"] = {}
    except ServiceError as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)
    return JsonResponse(payload)


def _format_report_datetime(value):
    if not value:
        return ""
    return timezone.localtime(value).strftime("%d/%m/%Y %H:%M")


def _format_report_date_range(start_date, end_date):
    if start_date and end_date:
        return f"{start_date.strftime('%d/%m/%Y')} to {end_date.strftime('%d/%m/%Y')}"
    if start_date:
        return f"From {start_date.strftime('%d/%m/%Y')}"
    if end_date:
        return f"Up to {end_date.strftime('%d/%m/%Y')}"
    return "All dates"


def _build_report_queryset(params):
    form = ReportFilterForm(params or None)
    queryset = AssetTransaction.objects.all()
    filter_summary = {
        "date_range": "All dates",
        "action": "All actions",
        "search": "All records",
    }

    if form.is_valid():
        start_date = form.cleaned_data.get("start_date")
        end_date = form.cleaned_data.get("end_date")
        action = form.cleaned_data.get("action")
        search = form.cleaned_data.get("search")

        filter_summary["date_range"] = _format_report_date_range(start_date, end_date)
        filter_summary["action"] = action or "All actions"
        filter_summary["search"] = search or "All records"

        if start_date:
            queryset = queryset.filter(checked_out_at__date__gte=start_date)
        if end_date:
            queryset = queryset.filter(checked_out_at__date__lte=end_date)
        if action:
            queryset = queryset.filter(action=action)
        if search:
            queryset = queryset.filter(
                Q(asset_barcode__icontains=search)
                | Q(asset_name_snapshot__icontains=search)
                | Q(user_name_snapshot__icontains=search)
            )

    return form, queryset, filter_summary


@admin_required
def report_view(request):
    form, queryset, filter_summary = _build_report_queryset(request.GET)

    context = {
        "form": form,
        "transactions": queryset.order_by("-checked_out_at")[:200],
        "open_count": AssetTransaction.objects.open().count(),
        "monthly_count": AssetTransaction.objects.filter(
            checked_out_at__date__gte=timezone.localdate() - timedelta(days=30)
        ).count(),
        "yearly_count": AssetTransaction.objects.filter(
            checked_out_at__date__gte=timezone.localdate() - timedelta(days=365)
        ).count(),
        "query_string": request.GET.urlencode(),
        "filter_summary": filter_summary,
        "summary": queryset.aggregate(
            total_records=Count("id"),
            open_records=Count("id", filter=Q(checked_in_at__isnull=True)),
        ),
    }
    return render(request, "asset_movement/reports.html", context)


@admin_required
def report_export_xlsx(request):
    _, queryset, filter_summary = _build_report_queryset(request.GET)
    transactions = queryset.order_by("-checked_out_at")
    rows = []
    for row in transactions:
        rows.append(
            {
                "asset_tag": row.asset_tag_snapshot or row.asset_barcode,
                "asset_name": row.asset_name_snapshot,
                "asset_barcode": row.asset_barcode,
                "user_name": row.user_name_snapshot or "-",
                "user_barcode": row.user_barcode or "-",
                "action": row.get_action_display(),
                "checked_out_at": _format_report_datetime(row.checked_out_at),
                "checked_in_at": _format_report_datetime(row.checked_in_at) or "-",
                "duration": str(row.duration_open).split(".")[0],
                "operator_name": row.operator_name or "-",
                "status": row.get_status_display(),
            }
        )

    metadata = {
        "generated_at": timezone.localtime(timezone.now()).strftime("%d/%m/%Y %H:%M"),
        "filters": filter_summary,
        "summary": {
            "total_records": queryset.count(),
            "open_records": queryset.filter(checked_in_at__isnull=True).count(),
            "open_count": AssetTransaction.objects.open().count(),
        },
    }
    filename = f"asset_movement_report_{timezone.localdate().strftime('%Y%m%d')}.xlsx"
    response = HttpResponse(
        build_report_xlsx_bytes(metadata, rows),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
