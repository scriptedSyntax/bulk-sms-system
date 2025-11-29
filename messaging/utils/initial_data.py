from django.db import transaction
from messaging.models import Hospital, MessageCategory

# >>> Edit this list only. The UI will be synced to match it. <<<
DEFAULTS = [
    "General",                   # fallback for misc announcements
    "Appointment Reminders",     # reminders for scheduled visits
    "Health Tips",               # wellness & prevention advice
    "Lab Results Notifications", # when lab/test results are ready
    "Vaccination Reminders",     # routine immunization schedules
    "Emergency Alerts",          # urgent updates, outbreaks, closures
    "Follow-up Care",            # post-treatment reminders, check-ins
    "Specialist Referrals",      # referrals or instructions for specialty care
    # Add/remove items above and re-sync to apply
]


def sync_categories_for_hospital(hospital, *, delete_extras: bool = True):
    """
    Make the hospital's MessageCategory rows match DEFAULTS.
    - Adds any missing DEFAULTS.
    - Deletes any categories not in DEFAULTS if delete_extras=True.
    """
    desired = set(DEFAULTS)
    with transaction.atomic():
        existing = set(
            MessageCategory.objects
            .filter(hospital=hospital)
            .values_list("name", flat=True)
        )

        # Add missing
        for name in desired - existing:
            MessageCategory.objects.create(hospital=hospital, name=name)

        # Optionally delete extras
        if delete_extras:
            MessageCategory.objects.filter(hospital=hospital).exclude(name__in=desired).delete()


def sync_default_categories(sender=None, **kwargs):
    """
    Post-migrate hook (and callable from a management command)
    to sync categories for all hospitals.
    """
    with transaction.atomic():
        for hosp in Hospital.objects.all():
            sync_categories_for_hospital(hosp, delete_extras=True)
