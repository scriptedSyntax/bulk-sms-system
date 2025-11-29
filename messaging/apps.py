from django.apps import AppConfig
from django.db.models.signals import post_migrate, post_save
import logging

logger = logging.getLogger(__name__)


class MessagingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "messaging"
    verbose_name = "Healthline Messaging"

    def ready(self):
        """
        Hook category sync into:
          - post_migrate (ensure defaults exist / aligned)
          - post_save(Hospital, created=True) (seed defaults for new hospitals)

        All imports are inside ready() to avoid AppRegistry issues during start/migrations.
        """
        try:
            from .models import Hospital
        except Exception as e:
            logger.debug("MessagingConfig.ready: models not available yet: %s", e)
            return

        try:
            from .utils.initial_data import (
                sync_default_categories,
                sync_categories_for_hospital,
            )
        except Exception as e:
            # Helpers not present — skip silently (keeps admin & app usable)
            logger.debug("initial_data helpers not available: %s", e)
            return

        # Keep DB categories aligned with DEFAULTS after any migration
        post_migrate.connect(
            sync_default_categories,
            sender=self,
            dispatch_uid="messaging_sync_default_categories_v1",
        )

        # Ensure a brand-new hospital gets default categories immediately
        def _seed_on_hospital_create(sender, instance, created, **kwargs):
            if created:
                try:
                    # On creation add missing defaults; don't delete extras.
                    sync_categories_for_hospital(instance, delete_extras=False)
                except Exception as exc:
                    logger.warning(
                        "Failed to seed categories for new hospital [%s]: %s",
                        getattr(instance, "name", instance),
                        exc,
                    )

        post_save.connect(
            _seed_on_hospital_create,
            sender=Hospital,
            dispatch_uid="messaging_seed_categories_on_hospital_create_v1",
        )
