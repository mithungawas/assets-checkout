import uuid

from django.db import models
from django.utils import timezone


class AssetTransactionQuerySet(models.QuerySet):
    def open(self):
        return self.filter(checked_in_at__isnull=True)

    def closed(self):
        return self.filter(checked_in_at__isnull=False)


class AssetTransaction(models.Model):
    class Action(models.TextChoices):
        CHECKOUT = "checkout", "Checkout"
        CHECKIN = "checkin", "Check-in"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    transaction_uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    asset_source_id = models.CharField(max_length=64, db_index=True)
    asset_barcode = models.CharField(max_length=128, db_index=True)
    asset_name_snapshot = models.CharField(max_length=255)
    asset_tag_snapshot = models.CharField(max_length=128, blank=True)
    user_source_id = models.CharField(max_length=64, blank=True, db_index=True)
    user_barcode = models.CharField(max_length=128, blank=True, db_index=True)
    user_name_snapshot = models.CharField(max_length=255, blank=True)
    action = models.CharField(max_length=16, choices=Action.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    checked_out_at = models.DateTimeField(default=timezone.now)
    checked_in_at = models.DateTimeField(null=True, blank=True, db_index=True)
    operator_name = models.CharField(max_length=150, blank=True)
    remarks = models.TextField(blank=True)
    source_payload = models.JSONField(default=dict, blank=True)

    objects = AssetTransactionQuerySet.as_manager()

    class Meta:
        ordering = ["-checked_out_at", "-id"]
        indexes = [
            models.Index(fields=["asset_source_id", "checked_in_at"]),
            models.Index(fields=["user_source_id", "checked_in_at"]),
            models.Index(fields=["checked_out_at"]),
        ]

    def close(self):
        self.checked_in_at = timezone.now()
        self.status = self.Status.CLOSED

    @property
    def is_open(self):
        return self.checked_in_at is None

    @property
    def duration_open(self):
        end_time = self.checked_in_at or timezone.now()
        return end_time - self.checked_out_at


class IntegrationSetting(models.Model):
    name = models.CharField(max_length=64, unique=True)
    value = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
