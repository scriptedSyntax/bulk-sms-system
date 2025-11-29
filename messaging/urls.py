from django.urls import path
from django.views.generic import TemplateView   # ← add this
from . import views

app_name = "messaging"

urlpatterns = [
    # Public landing + register (lead capture)
    path('', views.landing_view, name='landing'),
    path('register/', views.register_view, name='register'),

    # Authentication
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # App dashboard (auth)
    path('dashboard/', views.dashboard_view, name='dashboard'),

    # Staff Management (admin only)
    path('staff/remove/<int:staff_id>/', views.staff_remove_view, name='staff_remove'),
    path('staff/', views.staff_manage_view, name='staff_manage'),

    # Recipients
    path('recipients/', views.recipient_list_view, name='recipient_list'),
    path('recipients/edit/<int:recipient_id>/', views.recipient_edit_view, name='recipient_edit'),
    path('recipients/delete/<int:recipient_id>/', views.recipient_delete_view, name='recipient_delete'),
    path("recipients/add/", views.add_recipient, name="add_recipient"),

    # Messaging
    path('messages/send/', views.send_message_view, name='send_message'),
    path('messages/logs/', views.message_logs_view, name='message_logs'),
    path('template/by-category/<int:cat_id>/', views.fetch_template_by_category, name='fetch_template_by_category'),

    # export/import
    path('recipients/export/', views.export_recipients, name='recipient_export'),
    path('recipients/import/', views.import_recipients, name='recipient_import'),
    path('recipients/template/', views.download_recipient_template, name='recipient_template'),

    # Settings
    path("settings/", views.settings_view, name="settings"),

    # ---------- NEW: static legal pages ----------
    path("terms/", TemplateView.as_view(template_name="terms.html"), name="terms"),
    path("privacy/", TemplateView.as_view(template_name="privacy.html"), name="privacy"),
]
