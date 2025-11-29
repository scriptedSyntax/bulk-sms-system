from django.db import models
from django.contrib.auth.models import User
import uuid

class Hospital(models.Model):
    name = models.CharField(max_length=255)
    hospital_key = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # Contact details (only these; as requested)
    contact_email = models.EmailField(blank=True, null=True)
    contact_phone = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self):
        return self.name


class Staff(models.Model):
    ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('staff', 'Staff'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    hospital = models.ForeignKey(Hospital, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Recipient(models.Model):
    GROUP_CHOICES = [
        ("General", "General"),
        ("Mother and Baby Care", "Mother and Baby Care"),
        ("Chronic Disease Management", "Chronic Disease Management"),
        ("Physiotherapy and Rehabilitation", "Physiotherapy and Rehabilitation"),
        ("Palliative and Elderly Care", "Palliative and Elderly Care"),
        ("Emergency Care", "Emergency Care"),
        ("Custom Care", "Custom Care"),
    ]

    hospital = models.ForeignKey("Hospital", on_delete=models.CASCADE, related_name="recipients")
    phone_number = models.CharField(max_length=20)
    name = models.CharField(max_length=100, blank=True, null=True)
    note = models.TextField(blank=True, null=True)
    group = models.CharField(max_length=100, choices=GROUP_CHOICES, default="General")
    added_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name or self.phone_number} ({self.group})"

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "phone_number"],
                name="uniq_recipient_phone_per_hospital",
            )
        ]
        indexes = [
            models.Index(fields=["hospital", "phone_number"]),
            models.Index(fields=["hospital", "group"]),
        ]


class MessageCategory(models.Model):
    name = models.CharField(max_length=50)
    hospital = models.ForeignKey(Hospital, on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return self.name

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "name"],
                name="uniq_category_per_hospital",
            )
        ]


class MessageTemplate(models.Model):
    title = models.CharField(max_length=100)
    body = models.TextField()
    category = models.ForeignKey(MessageCategory, on_delete=models.CASCADE)
    hospital = models.ForeignKey(Hospital, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.title} ({self.category.name})"

    class Meta:
        indexes = [
            models.Index(fields=["hospital", "category"]),
        ]


class MessageLog(models.Model):
    recipient = models.ForeignKey(Recipient, on_delete=models.CASCADE)
    message_text = models.TextField()
    category = models.ForeignKey(MessageCategory, on_delete=models.SET_NULL, null=True)
    sender = models.ForeignKey(Staff, on_delete=models.SET_NULL, null=True)
    status = models.CharField(max_length=10, choices=[('sent', 'sent'), ('failed', 'failed')])
    sent_at = models.DateTimeField(auto_now_add=True)
    delivery_report_id = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"To {self.recipient.phone_number} - {self.status}"


class MessagingSettings(models.Model):
    hospital = models.OneToOneField(Hospital, on_delete=models.CASCADE, related_name="messaging_settings")
    provider = models.CharField(max_length=50, choices=[("twilio", "Twilio"), ("other", "Other")])
    api_key = models.CharField(max_length=255, blank=True, null=True)
    sender_id = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return f"{self.hospital.name} - {self.provider}"


# ---------- Public “Register” (lead capture) ----------
class AccessRequest(models.Model):
    VOLUME_CHOICES = [
        ("<1k", "< 1,000 / month"),
        ("1-5k", "1,000 – 5,000 / month"),
        ("5-25k", "5,000 – 25,000 / month"),
        (">25k", "> 25,000 / month"),
    ]
    USE_CASE_CHOICES = [
        ("appointments", "Appointment reminders"),
        ("followups", "Follow-up care / chronic care"),
        ("vaccinations", "Vaccination reminders"),
        ("results", "Lab result notifications"),
        ("emergency", "Emergency alerts"),
        ("other", "Other"),
    ]

    org_name = models.CharField(max_length=255)
    contact_name = models.CharField(max_length=255)
    work_email = models.EmailField()
    phone = models.CharField(max_length=50)
    use_case = models.CharField(max_length=30, choices=USE_CASE_CHOICES)
    volume_estimate = models.CharField(max_length=10, choices=VOLUME_CHOICES)
    notes = models.TextField(blank=True)

    consent = models.BooleanField(default=False)

    # Optional campaign metadata
    utm_source = models.CharField(max_length=100, blank=True)
    utm_medium = models.CharField(max_length=100, blank=True)
    utm_campaign = models.CharField(max_length=100, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.org_name} – {self.contact_name} ({self.work_email})"
