from datetime import datetime

from django.shortcuts import redirect, render
from django.utils import timezone

from .decorators import operator_or_admin_required
from .forms import BarcodeLookupForm
from .models import AssetTransaction
from .services.http_client import ServiceError
from .services.koha import KohaClient
from .services.snipeit import SnipeITClient


def _unwrap_payload(data):
    if isinstance(data, dict):
        if isinstance(data.get("payload"), dict):
            payload = data["payload"]
            for key in ("hardware", "patron", "item"):
                if isinstance(payload.get(key), dict):
                    return payload[key]
            return payload
        for key in ("hardware", "patron", "item"):
            if isinstance(data.get(key), dict):
                return data[key]
    return data if isinstance(data, dict) else {}


def _asset_display_payload(raw):
    asset = _unwrap_payload(raw)
    assigned = asset.get("assigned_to") or {}
    location = asset.get("location") or {}
    model = asset.get("model") or {}
    status = asset.get("status_label") or asset.get("status") or asset.get("status_label_pending")
    return {
        "asset_tag": asset.get("asset_tag", ""),
        "serial": asset.get("serial", ""),
        "name": asset.get("name", ""),
        "status": status if not isinstance(status, dict) else status.get("label", ""),
        "model": model.get("name", "") if isinstance(model, dict) else str(model or ""),
        "category": (asset.get("category") or {}).get("name", "") if isinstance(asset.get("category"), dict) else "",
        "location": location.get("name", "") if isinstance(location, dict) else str(location or ""),
        "assigned_to": " ".join(
            part
            for part in [
                (assigned.get("first_name") or assigned.get("firstname") or "").strip(),
                (assigned.get("last_name") or assigned.get("surname") or "").strip(),
            ]
            if part
        ).strip() or assigned.get("name", ""),
        "image": asset.get("image", ""),
        "raw": asset,
    }


def _student_display_payload(raw):
    patron = _unwrap_payload(raw)
    address_parts = [
        patron.get("address", ""),
        patron.get("address2", ""),
        patron.get("city", ""),
        patron.get("state", ""),
        patron.get("postal_code", ""),
        patron.get("country", ""),
    ]
    return {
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
        "address": ", ".join([part for part in address_parts if part]),
        "borrowernumber": patron.get("borrowernumber", ""),
        "dateexpiry": patron.get(
            "dateexpiry",
            patron.get("expiry", patron.get("date_expiry", patron.get("expiry_date", ""))),
        ),
        "photo_url": patron.get("photo_url", ""),
        "raw": patron,
    }


def _parse_koha_date(value):
    if not value:
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _student_expiry_status(student):
    if not student:
        return False, "", None
    expiry_raw = (
        student.get("dateexpiry")
        or student.get("expiry")
        or student.get("date_expiry")
        or student.get("expiry_date")
    )
    expiry_date = _parse_koha_date(expiry_raw)
    if not expiry_date:
        return False, "", None
    from django.utils import timezone
    today = timezone.localdate()
    if expiry_date <= today:
        return True, f"Patron's card expired on {expiry_date.strftime('%d/%m/%Y')} in Koha.", expiry_date
    return False, f"Patron's card expires on {expiry_date.strftime('%d/%m/%Y')} in Koha.", expiry_date


def _asset_holding_card(transaction, snipe=None):
    snipe = snipe or SnipeITClient()
    asset = None
    raw_asset = {}
    source_payload = transaction.source_payload if isinstance(transaction.source_payload, dict) else {}
    if isinstance(source_payload.get("asset"), dict):
        raw_asset = source_payload["asset"]
        asset = _asset_display_payload(raw_asset)
        asset["photo_url"] = snipe.build_asset_photo_url(raw_asset) or snipe.build_asset_photo_url(asset)

    if asset is None and snipe.configured:
        try:
            asset_response = snipe.get_asset_by_barcode(transaction.asset_barcode)
            asset = _asset_display_payload(asset_response.data)
            asset["photo_url"] = snipe.build_asset_photo_url(asset)
        except ServiceError:
            asset = None

    if asset is None:
        asset = {
            "asset_tag": transaction.asset_tag_snapshot or transaction.asset_barcode,
            "serial": "",
            "name": transaction.asset_name_snapshot,
            "status": transaction.status,
            "model": "",
            "category": "",
            "location": "",
            "assigned_to": transaction.user_name_snapshot or "",
            "photo_url": "",
            "raw": {},
        }

    holding_since = timezone.localtime(transaction.checked_out_at) if transaction.checked_out_at else None
    asset.update(
        {
            "asset_barcode": transaction.asset_barcode,
            "holding_since": holding_since,
            "holding_since_display": holding_since.strftime("%d/%m/%Y %H:%M") if holding_since else "",
            "current_holder": transaction.user_name_snapshot or transaction.user_barcode or "-",
            "operator_name": transaction.operator_name or "-",
        }
    )
    return asset


@operator_or_admin_required
def asset_index(request):
    form = BarcodeLookupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        return redirect("asset_movement:asset_detail", asset_barcode=form.cleaned_data["barcode"].strip())

    recent_assets = []
    seen = set()
    for tx in AssetTransaction.objects.order_by("-checked_out_at").only(
        "asset_barcode", "asset_name_snapshot"
    ):
        if tx.asset_barcode in seen:
            continue
        seen.add(tx.asset_barcode)
        recent_assets.append(tx)
        if len(recent_assets) >= 20:
            break

    return render(request, "asset_movement/assets_index.html", {"form": form, "recent_assets": recent_assets})


@operator_or_admin_required
def asset_detail(request, asset_barcode):
    snipe = SnipeITClient()
    asset = None
    lookup_error = None
    lookup_notice = None
    fallback_tx = AssetTransaction.objects.filter(asset_barcode__iexact=asset_barcode).order_by("-checked_out_at").first()

    try:
        if snipe.configured:
            asset_response = snipe.get_asset_by_barcode(asset_barcode)
            asset = _asset_display_payload(asset_response.data)
            asset["photo_url"] = snipe.build_asset_photo_url(asset)
        elif fallback_tx:
            asset = {
                "asset_tag": fallback_tx.asset_tag_snapshot or fallback_tx.asset_barcode,
                "serial": "",
                "name": fallback_tx.asset_name_snapshot,
                "status": fallback_tx.status,
                "model": "",
                "category": "",
                "location": "",
                "assigned_to": fallback_tx.user_name_snapshot or "",
                "photo_url": "",
                "raw": {},
            }
            lookup_notice = "Snipe-IT is not configured yet, so this page is showing local transaction history only."
    except ServiceError as exc:
        lookup_error = str(exc)

    txs = AssetTransaction.objects.filter(asset_barcode__iexact=asset_barcode).order_by("-checked_out_at")[:25]
    open_tx = AssetTransaction.objects.open().filter(asset_barcode__iexact=asset_barcode).first()

    context = {
        "asset_barcode": asset_barcode,
        "asset": asset,
        "lookup_error": lookup_error,
        "lookup_notice": lookup_notice,
        "transactions": txs,
        "open_tx": open_tx,
    }
    return render(request, "asset_movement/asset_detail.html", context)


@operator_or_admin_required
def student_index(request):
    form = BarcodeLookupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        return redirect("asset_movement:patron_detail", cardnumber=form.cleaned_data["barcode"].strip())

    recent_students = []
    seen = set()
    for tx in AssetTransaction.objects.order_by("-checked_out_at").only(
        "user_barcode", "user_name_snapshot"
    ):
        if not tx.user_barcode or tx.user_barcode in seen:
            continue
        seen.add(tx.user_barcode)
        recent_students.append(tx)
        if len(recent_students) >= 20:
            break

    return render(request, "asset_movement/students_index.html", {"form": form, "recent_students": recent_students})


@operator_or_admin_required
def student_detail(request, cardnumber):
    koha = KohaClient()
    snipe = SnipeITClient()
    student = None
    lookup_error = None
    lookup_notice = None
    fallback_tx = AssetTransaction.objects.filter(user_barcode__iexact=cardnumber).order_by("-checked_out_at").first()

    try:
        if koha.configured:
            student = _student_display_payload(koha.get_patron_by_cardnumber(cardnumber))
            borrowernumber = student.get("borrowernumber") or student.get("patron_id")
            if borrowernumber:
                student["photo_url"] = koha.get_patron_photo_data_url(borrowernumber)
            is_expired, expiry_message, expiry_date = _student_expiry_status(student)
            student["is_expired"] = is_expired
            student["expiry_message"] = expiry_message
            student["expiry_date"] = expiry_date.strftime("%d/%m/%Y") if expiry_date else ""
        elif fallback_tx:
            student = {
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
                "dateexpiry": "",
                "photo_url": "",
                "is_expired": False,
                "expiry_message": "",
                "expiry_date": "",
                "raw": {},
            }
            lookup_notice = "Koha is not configured yet, so this page is showing local transaction history only."
    except ServiceError as exc:
        lookup_error = str(exc)

    txs = AssetTransaction.objects.filter(user_barcode__iexact=cardnumber).order_by("-checked_out_at")[:25]
    open_txs = AssetTransaction.objects.open().filter(user_barcode__iexact=cardnumber).order_by("-checked_out_at")
    open_assets = [_asset_holding_card(tx, snipe=snipe) for tx in open_txs]
    open_tx_count = len(open_assets)

    context = {
        "cardnumber": cardnumber,
        "student": student,
        "lookup_error": lookup_error,
        "lookup_notice": lookup_notice,
        "transactions": txs,
        "open_transactions": open_txs,
        "open_assets": open_assets,
        "open_tx_count": open_tx_count,
    }
    return render(request, "asset_movement/student_detail.html", context)
