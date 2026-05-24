import base64

from django.conf import settings

from .http_client import BasicAuthMixin, ServiceError, SimpleHttpClient

try:
    import mysql.connector as mysql_connector
except Exception:  # pragma: no cover
    mysql_connector = None


class KohaClient(BasicAuthMixin):
    def __init__(self):
        headers = {}
        auth_mode = settings.KOHA.get("AUTH_MODE", "basic").lower()
        if auth_mode == "basic" and settings.KOHA.get("USERNAME"):
            headers.update(
                self.build_basic_auth_header(
                    settings.KOHA.get("USERNAME"),
                    settings.KOHA.get("PASSWORD", ""),
                )
            )
        self.client = SimpleHttpClient(settings.KOHA["BASE_URL"], headers=headers)

    @property
    def configured(self):
        return bool(settings.KOHA.get("USERNAME"))

    def get_patron_by_cardnumber(self, cardnumber):
        if not self.configured:
            raise ServiceError("Koha authentication is not configured.")
        response = self.client._request("GET", "/api/v1/patrons", query={"cardnumber": cardnumber})
        patrons = response.data or []
        if not patrons:
            return None
        for patron in patrons:
            if str(patron.get("cardnumber", "")).lower() == str(cardnumber).lower():
                return patron
        return patrons[0]

    def get_patron_photo_blob(self, borrowernumber):
        db = settings.KOHA_DB
        if mysql_connector is None:
            raise ServiceError("Koha database connector is not available.")
        if not db.get("USER") or not db.get("PASSWORD"):
            raise ServiceError("Koha database credentials are not configured.")

        conn = None
        try:
            conn = mysql_connector.connect(
                host=db["HOST"],
                user=db["USER"],
                password=db["PASSWORD"],
                database=db["NAME"] or None,
                port=db["PORT"],
            )
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT imagefile
                FROM patronimage
                WHERE borrowernumber = %s
                LIMIT 1
                """,
                (borrowernumber,),
            )
            row = cursor.fetchone()
            if not row or not row[0]:
                return b""
            return bytes(row[0])
        except Exception as exc:
            raise ServiceError(f"Unable to load Koha patron photo: {exc}") from exc
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    def get_patron_photo_data_url(self, borrowernumber):
        blob = self.get_patron_photo_blob(borrowernumber)
        if not blob:
            return ""

        mime_type = "image/jpeg"
        if blob.startswith(b"\x89PNG\r\n\x1a\n"):
            mime_type = "image/png"
        elif blob.startswith(b"GIF87a") or blob.startswith(b"GIF89a"):
            mime_type = "image/gif"
        elif blob.startswith(b"RIFF") and blob[8:12] == b"WEBP":
            mime_type = "image/webp"

        encoded = base64.b64encode(blob).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"
