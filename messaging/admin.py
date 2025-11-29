from django.contrib import admin
from .models import (
    Hospital,
    Staff,
    Recipient,
    MessageCategory,
    MessageTemplate,
    MessageLog,
    MessagingSettings,
    AccessRequest,
)


@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    list_display = ("name", "hospital_key", "contact_email", "contact_phone", "created_at")
    search_fields = ("name", "contact_email", "contact_phone")
    readonly_fields = ("hospital_key", "created_at")


@admin.register(Staff)
class StaffAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "hospital", "created_at")
    list_filter = ("role", "hospital")
    search_fields = ("user__username", "hospital__name")
    autocomplete_fields = ("user", "hospital")


@admin.register(Recipient)
class RecipientAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "name", "group", "hospital", "added_at")
    list_filter = ("group", "hospital")
    search_fields = ("name", "phone_number", "note")
    date_hierarchy = "added_at"
    autocomplete_fields = ("hospital",)


@admin.register(MessageCategory)
class MessageCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "hospital")
    list_filter = ("hospital",)
    search_fields = ("name",)
    autocomplete_fields = ("hospital",)


@admin.register(MessageTemplate)
class MessageTemplateAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "hospital")
    list_filter = ("hospital", "category")
    search_fields = ("title", "body")
    autocomplete_fields = ("category", "hospital")


@admin.register(MessageLog)
class MessageLogAdmin(admin.ModelAdmin):
    list_display = ("recipient", "status", "sent_at", "sender", "category")
    list_filter = ("status", "category", "sender__hospital")
    search_fields = ("recipient__phone_number", "message_text")
    date_hierarchy = "sent_at"
    raw_id_fields = ("recipient", "sender", "category")


@admin.register(MessagingSettings)
class MessagingSettingsAdmin(admin.ModelAdmin):
    list_display = ("hospital", "provider", "sender_id", "api_key_masked")
    list_filter = ("provider",)
    search_fields = ("hospital__name", "sender_id")
    autocomplete_fields = ("hospital",)

    def api_key_masked(self, obj):
        key = (obj.api_key or "")
        if not key:
            return "—"
        if len(key) <= 6:
            return ("*" * max(0, len(key) - 2)) + key[-2:]
        return f"{key[:3]}…{key[-3:]}"
    api_key_masked.short_description = "API key"


# ---------- Public Register leads ----------
@admin.register(AccessRequest)
class AccessRequestAdmin(admin.ModelAdmin):
    list_display = ("org_name", "contact_name", "work_email", "phone", "use_case", "volume_estimate", "created_at")
    list_filter = ("use_case", "volume_estimate", "created_at")
    search_fields = ("org_name", "contact_name", "work_email", "phone", "notes", "utm_source", "utm_medium", "utm_campaign")
    date_hierarchy = "created_at"
