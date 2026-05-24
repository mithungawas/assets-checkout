from django.apps import AppConfig


class AssetMovementConfig(AppConfig):
    name = 'asset_movement'
    default_auto_field = 'django.db.models.BigAutoField'
    verbose_name = 'Asset Movement'

    def ready(self):
        from . import signals  # noqa: F401
