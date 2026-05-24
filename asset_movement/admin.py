from django.contrib import admin

from .models import AssetTransaction, IntegrationSetting


@admin.register(AssetTransaction)
class AssetTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_uuid",
        "asset_barcode",
        "asset_name_snapshot",
        "user_name_snapshot",
        "action",
        "status",
        "checked_out_at",
        "checked_in_at",
    )
    list_filter = ("action", "status", "checked_out_at", "checked_in_at")
    search_fields = (
        "asset_barcode",
        "asset_name_snapshot",
        "user_barcode",
        "user_name_snapshot",
        "asset_source_id",
        "user_source_id",
    )
    readonly_fields = ("transaction_uuid", "checked_out_at")


@admin.register(IntegrationSetting)
class IntegrationSettingAdmin(admin.ModelAdmin):
    list_display = ("name", "updated_at")
    search_fields = ("name",)
