from urllib.parse import quote

from django.conf import settings

from .http_client import ServiceError, SimpleHttpClient


class SnipeITClient:
    def __init__(self):
        headers = {}
        token = settings.SNIPEIT.get("API_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self.client = SimpleHttpClient(settings.SNIPEIT["BASE_URL"], headers=headers)

    @property
    def configured(self):
        return bool(settings.SNIPEIT.get("API_TOKEN"))

    def get_asset_by_barcode(self, barcode):
        if not self.configured:
            raise ServiceError("Snipe-IT API token is not configured.")
        return self.client._request("GET", f"/api/v1/hardware/bytag/{quote(str(barcode))}")

    def build_asset_photo_url(self, asset_payload):
        asset = asset_payload or {}
        image_name = asset.get("image") or ""
        model = asset.get("model") or {}
        model_image = model.get("image") if isinstance(model, dict) else ""

        def normalize_image_url(value, folder):
            if not value:
                return ""
            value = str(value).strip()
            if value.startswith(("http://", "https://")):
                return value
            if value.startswith("//"):
                return f"https:{value}"
            if value.startswith("/"):
                return f"{self.client.base_url}{value}"
            if value.startswith("uploads/"):
                return f"{self.client.base_url}/{value}"
            return f"{self.client.base_url}/uploads/{folder}/{value}"

        if image_name:
            return normalize_image_url(image_name, "assets")
        if model_image:
            return normalize_image_url(model_image, "models")
        return ""

    def checkout_asset(self, asset_id, assigned_user_id, note=""):
        if not self.configured:
            raise ServiceError("Snipe-IT API token is not configured.")
        payload = {
            "checkout_to_type": "user",
            "assigned_user": assigned_user_id,
        }
        if note:
            payload["note"] = note
        return self.client._request("POST", f"/api/v1/hardware/{asset_id}/checkout", json_body=payload)

    def checkin_asset(self, asset_id, note=""):
        if not self.configured:
            raise ServiceError("Snipe-IT API token is not configured.")
        payload = {}
        if note:
            payload["note"] = note
        return self.client._request("POST", f"/api/v1/hardware/{asset_id}/checkin", json_body=payload)
