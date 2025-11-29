from io import BytesIO
import openpyxl

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.http import JsonResponse, HttpResponse
from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from datetime import timedelta
from openpyxl.worksheet.datavalidation import DataValidation

from django.urls import reverse
from django.core.mail import send_mail
from django.conf import settings

from .models import (
    Hospital, Staff, Recipient, MessageCategory, MessageTemplate, MessageLog,
    MessagingSettings, AccessRequest
)
from .forms import (
    StaffCreationForm, RecipientForm, MessageForm,
    ProfileSettingsForm, HospitalSettingsForm, MessagingSettingsForm,
    AccessRequestForm
)

# ---------- helpers ----------

def get_staff_or_logout(request):
    try:
        return Staff.objects.select_related("hospital").get(user=request.user)
    except Staff.DoesNotExist:
        messages.error(request, "Your account is not linked to a hospital.")
        logout(request)
        return None

def _group_choices():
    return Recipient._meta.get_field("group").choices or []

def normalize_group_value(value):
    if not value:
        return None
    values = [v for (v, _disp) in _group_choices()]
    mapping = {v.lower(): v for v in values}
    return mapping.get(str(value).strip().lower())

# ---------- public: landing + register (lead capture) ----------

def landing_view(request):
    """
    Public marketing one-pager + Register form (lead capture).
    """
    form = AccessRequestForm()
    submitted = request.GET.get("success") == "1"
    return render(request, "landing.html", {"form": form, "submitted": submitted})

from django.contrib import messages
from django.shortcuts import render, redirect
from django.urls import reverse
from django.conf import settings
from django.core.mail import send_mail
from django.contrib import messages
from django.conf import settings
from django.core.mail import send_mail
from .forms import AccessRequestForm

def register_view(request):
    if request.method == "POST":
        form = AccessRequestForm(request.POST)
        if not form.is_valid():
            # Show detailed errors during development to see the exact cause
            # (Example: {'use_case': ['Select a valid choice. ...']})
            messages.error(
                request,
                "There were errors with your submission: " + form.errors.as_text()
            )
            return render(request, "register.html", {"form": form})

        access_req = form.save(commit=False)
        access_req.utm_source = request.GET.get("utm_source", "")[:100]
        access_req.utm_medium = request.GET.get("utm_medium", "")[:100]
        access_req.utm_campaign = request.GET.get("utm_campaign", "")[:100]
        access_req.save()

        try:
            to_addr = getattr(settings, "SUPPORT_EMAIL", "support@stackshift.health")
            from_addr = getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@stackshift.health")
            subject = "New Registration (lead) – Healthline SMS"
            body = (
                f"Org: {access_req.org_name}\n"
                f"Contact: {access_req.contact_name}\n"
                f"Email: {access_req.work_email}\n"
                f"Phone: {access_req.phone}\n"
                f"Use case: {access_req.get_use_case_display()}\n"
                f"Volume: {access_req.get_volume_estimate_display()}\n"
                f"Notes:\n{access_req.notes}\n\n"
                f"UTM: {access_req.utm_source}/{access_req.utm_medium}/{access_req.utm_campaign}\n"
            )
            # During dev, consider fail_silently=False to catch email issues
            send_mail(subject, body, from_addr, [to_addr], fail_silently=True)
        except Exception:
            # swallow email errors if desired
            pass

        messages.success(request, "Thanks for registering — our team will contact you.")
        # Re-render with fresh form (your current UX). If you prefer PRG, switch to a redirect.
        return render(request, "register.html", {"form": AccessRequestForm()})

    # GET
    form = AccessRequestForm()
    return render(request, "register.html", {"form": form})
# ---------- auth ----------

def login_view(request):
    if request.method == 'POST':
        u = request.POST['username']
        p = request.POST['password']
        user = authenticate(request, username=u, password=p)
        if user:
            login(request, user)
            return redirect('messaging:dashboard')
        return render(request, 'login.html', {'error': 'Invalid credentials'})
    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    return redirect('messaging:login')

# ---------- dashboard ----------

def dashboard_view(request):
    if not request.user.is_authenticated:
        return redirect('messaging:login')
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect('messaging:login')
    context = {'staff': staff, 'is_admin': staff.role == 'admin'}
    return render(request, 'dashboard.html', context)

# ---------- staff ----------

@login_required
def staff_manage_view(request):
    me = get_staff_or_logout(request)
    if not me:
        return redirect('messaging:login')
    if me.role != 'admin':
        return redirect('messaging:dashboard')

    team = Staff.objects.filter(hospital=me.hospital).exclude(user=request.user)

    edit_id = request.GET.get('edit')
    edit_member = None
    if edit_id:
        edit_member = get_object_or_404(Staff, id=edit_id, hospital=me.hospital)
        form = StaffCreationForm(
            initial={'username': edit_member.user.username, 'role': edit_member.role},
            editing_user_id=edit_member.user_id,
        )
    else:
        form = StaffCreationForm()

    if request.method == 'POST':
        if 'edit_id' in request.POST:
            edit_member = get_object_or_404(Staff, id=request.POST['edit_id'], hospital=me.hospital)
            form = StaffCreationForm(request.POST, editing_user_id=edit_member.user_id)
            if form.is_valid():
                user = edit_member.user
                user.username = form.cleaned_data['username']
                if form.cleaned_data['password']:
                    user.password = make_password(form.cleaned_data['password'])
                user.save()
                edit_member.role = form.cleaned_data['role']
                edit_member.save()
                return redirect('messaging:staff_manage')
        else:
            form = StaffCreationForm(request.POST)
            if form.is_valid():
                with transaction.atomic():
                    user = get_user_model().objects.create(
                        username=form.cleaned_data['username'],
                        password=make_password(form.cleaned_data['password']),
                    )
                    Staff.objects.create(
                        user=user, role=form.cleaned_data['role'], hospital=me.hospital
                    )
                return redirect('messaging:staff_manage')

    return render(request, 'staff_manage.html', {
        'form': form,
        'team': team,
        'edit_mode': bool(edit_id),
        'edit_member': edit_member,
    })

@login_required
def staff_remove_view(request, staff_id):
    me = get_staff_or_logout(request)
    if not me or me.role != 'admin':
        return redirect('messaging:dashboard')
    member = get_object_or_404(Staff, id=staff_id, hospital=me.hospital)
    if member.user_id == request.user.id:
        messages.error(request, "You cannot remove yourself.")
        return redirect('messaging:staff_manage')
    member.user.delete()
    messages.success(request, "Staff removed.")
    return redirect('messaging:staff_manage')

# ---------- recipients ----------

@login_required
def recipient_list_view(request):
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect('messaging:login')

    recipients_qs = Recipient.objects.filter(hospital=staff.hospital)

    q = (request.GET.get("q") or "").strip()
    filter_group = (request.GET.get("filter_group") or "").strip()
    last_contacted = (request.GET.get("last_contacted") or "").strip()

    if q:
        recipients_qs = recipients_qs.filter(
            Q(name__icontains=q) |
            Q(phone_number__icontains=q) |
            Q(note__icontains=q)
        )

    norm_group = normalize_group_value(filter_group)
    if norm_group:
        recipients_qs = recipients_qs.filter(group=norm_group)

    recipients_qs = recipients_qs.annotate(
        messages_sent=Count('messagelog', filter=Q(messagelog__status='sent')),
        last_contacted=Max('messagelog__sent_at')
    )

    now = timezone.now()
    if last_contacted == "never":
        recipients_qs = recipients_qs.filter(messages_sent=0)
    elif last_contacted == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        recipients_qs = recipients_qs.filter(last_contacted__gte=start)
    elif last_contacted == "7d":
        recipients_qs = recipients_qs.filter(last_contacted__gte=now - timedelta(days=7))
    elif last_contacted == "30d":
        recipients_qs = recipients_qs.filter(last_contacted__gte=now - timedelta(days=30))

    recipients_qs = recipients_qs.order_by('-last_contacted', '-added_at')

    edit_id = request.GET.get("edit")
    instance = None
    if edit_id:
        instance = get_object_or_404(Recipient, id=edit_id, hospital=staff.hospital)

    if request.method == "POST":
        form = RecipientForm(request.POST, instance=instance)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.hospital = staff.hospital
            obj.group = normalize_group_value(form.cleaned_data.get("group")) or "General"
            obj.save()
            return redirect("messaging:recipient_list")
    else:
        form = RecipientForm(instance=instance)

    groups = _group_choices()

    return render(
        request,
        "recipient_list.html",
        {
            "form": form,
            "recips": recipients_qs,
            "groups": groups,
            "edit_mode": bool(instance),
            "edit_recipient": instance,
            "q": q,
            "filter_group": norm_group or "all",
            "last_contacted": last_contacted,
        },
    )

@login_required
def add_recipient(request):
    if request.method == "POST":
        staff = get_staff_or_logout(request)
        if not staff:
            return redirect('messaging:login')

        name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone_number", "").strip().replace(" ", "")
        note  = request.POST.get("note", "").strip()
        group_in = request.POST.get("group")
        group = normalize_group_value(group_in) or "General"

        if phone:
            if Recipient.objects.filter(phone_number=phone, hospital=staff.hospital).exists():
                messages.warning(request, f"Recipient {phone} already exists.")
            else:
                Recipient.objects.create(
                    name=name,
                    phone_number=phone,
                    group=group,
                    note=note,
                    hospital=staff.hospital
                )
        return redirect('messaging:recipient_list')
    return redirect('messaging:recipient_list')

@login_required
def recipient_edit_view(request, recipient_id):
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect('messaging:login')

    recipient = get_object_or_404(Recipient, id=recipient_id, hospital=staff.hospital)
    form = RecipientForm(request.POST or None, instance=recipient)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.group = normalize_group_value(form.cleaned_data.get("group")) or "General"
        obj.hospital = staff.hospital
        obj.save()
        return redirect('messaging:recipient_list')

    return render(request, 'recipient_edit.html', {'form': form, 'recipient': recipient})

@login_required
def recipient_delete_view(request, recipient_id):
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect('messaging:login')

    recipient = get_object_or_404(Recipient, id=recipient_id, hospital=staff.hospital)
    if request.method == 'POST':
        recipient.delete()
        return redirect('messaging:recipient_list')
    return render(request, 'recipient_confirm_delete.html', {'recipient': recipient})

# ---------- messaging ----------

@login_required
def send_message_view(request):
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect('messaging:login')

    ids_param = (request.GET.get('ids') or '').strip()
    preselected_ids = []
    if ids_param:
        preselected_ids = [int(x) for x in ids_param.split(',') if x.isdigit()]

    selected_group = request.POST.get('group') if request.method == 'POST' else request.GET.get('group')

    if preselected_ids:
        recipients_qs = Recipient.objects.filter(hospital=staff.hospital, id__in=preselected_ids).order_by('name', 'phone_number')
        form = MessageForm(staff.hospital, request.POST or None, group=None)
        form.fields['recipients'].queryset = recipients_qs
        if request.method == 'GET':
            form.initial['recipients'] = preselected_ids
        all_recipients = recipients_qs
        preselected_mode = True
    else:
        form = MessageForm(staff.hospital, request.POST or None, group=selected_group)
        all_recipients = Recipient.objects.filter(hospital=staff.hospital).order_by('name', 'phone_number')
        preselected_mode = False

    if request.method == "POST" and form.is_valid():
        # TODO: integrate SMS provider and create MessageLog entries
        return redirect('messaging:message_logs')

    return render(request, 'send_message.html', {
        'form': form,
        'selected_group': selected_group or "all",
        'all_recipients': all_recipients,
        'staff': staff,
        'preselected_mode': preselected_mode,
        'preselected_count': len(preselected_ids),
    })


@login_required
def message_logs_view(request):
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect('messaging:login')
    logs = (MessageLog.objects
            .filter(sender__hospital=staff.hospital)
            .select_related("recipient", "category", "sender")
            .order_by("-sent_at"))
    return render(request, 'message_logs.html', {'logs': logs})

# ---------- export / import / templates ----------

@login_required
def export_recipients(request):
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect('messaging:login')

    recs = Recipient.objects.filter(hospital=staff.hospital).order_by('name', 'phone_number')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Recipients"

    ws.append(['phone_number', 'name', 'note', 'group'])
    for r in recs:
        ws.append([r.phone_number, r.name or '', r.note or '', r.group or 'General'])

    today = timezone.now().date().isoformat()
    filename = f"Export_{today}.xlsx"

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)

    response = HttpResponse(
        stream,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response

@login_required
def import_recipients(request):
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect('messaging:login')

    if request.method == 'POST' and request.FILES.get('file'):
        try:
            wb = openpyxl.load_workbook(request.FILES['file'])
        except Exception:
            messages.error(request, "Could not read the uploaded file.")
            return redirect('messaging:recipient_list')

        ws = wb.active
        new_count, skipped = 0, 0

        for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row:
                continue

            phone = str(row[0]).strip().replace(" ", "") if len(row) >= 1 and row[0] else ""
            name  = (row[1] or '').strip() if len(row) >= 2 else ''
            note  = (row[2] or '').strip() if len(row) >= 3 else ''
            raw_group = (row[3] or '').strip() if len(row) >= 4 else ''

            if not phone:
                continue

            if Recipient.objects.filter(phone_number=phone, hospital=staff.hospital).exists():
                skipped += 1
                continue

            group = normalize_group_value(raw_group) or "General"

            Recipient.objects.create(
                phone_number=phone,
                name=name,
                note=note,
                group=group,
                hospital=staff.hospital
            )
            new_count += 1

        messages.success(request, f"Imported {new_count} new recipients. Skipped {skipped} duplicates.")
        return redirect('messaging:recipient_list')

    messages.error(request, "No file uploaded or invalid request.")
    return redirect('messaging:recipient_list')

@login_required
def fetch_template_by_category(request, cat_id):
    staff = get_staff_or_logout(request)
    if not staff:
        return JsonResponse({'body': ''})
    template = MessageTemplate.objects.filter(category_id=cat_id, hospital=staff.hospital).first()
    return JsonResponse({'body': template.body if template else ''})

@login_required
def download_recipient_template(request):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Recipients"

    ws.append(['phone_number', 'name', 'note', 'group'])
    ws.append(['+2547XXXXXXXX', 'Jane Doe', 'Diabetes program', 'General'])

    choices = [v for (v, _disp) in Recipient._meta.get_field('group').choices or []]
    data_ws = wb.create_sheet("Data")
    for i, g in enumerate(choices, start=1):
        data_ws.cell(row=i, column=1).value = g
    data_ws.sheet_state = 'hidden'

    last_row = 500
    dv = DataValidation(
        type="list",
        formula1=f"=Data!$A$1:$A${len(choices)}",
        allow_blank=True
    )
    ws.add_data_validation(dv)
    dv.add(f"D2:D{last_row}")

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)

    response = HttpResponse(
        stream,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="Recipients Template.xlsx"'
    return response

# ---------- settings ----------

@login_required
def settings_view(request):
    staff = get_staff_or_logout(request)
    if not staff:
        return redirect("messaging:login")

    messaging_settings, _ = MessagingSettings.objects.get_or_create(hospital=staff.hospital)

    profile_form = ProfileSettingsForm(request.POST or None, instance=staff.user)
    hospital_form = HospitalSettingsForm(request.POST or None, instance=staff.hospital)
    messaging_form = MessagingSettingsForm(request.POST or None, instance=messaging_settings)

    if request.method == "POST":
        if "profile_submit" in request.POST:
            if profile_form.is_valid():
                profile_form.save()
                if profile_form.password_changed:
                    update_session_auth_hash(request, staff.user)
                messages.success(request, "Profile updated successfully.")
                return redirect("messaging:settings")
            messages.error(request, "Please correct the errors in the Profile section.")

        elif staff.role == "admin" and "hospital_submit" in request.POST:
            if hospital_form.is_valid():
                hospital_form.save()
                messages.success(request, "Hospital settings updated successfully.")
                return redirect("messaging:settings")
            messages.error(request, "Please correct the errors in the Hospital section.")

        elif staff.role == "admin" and "messaging_submit" in request.POST:
            if messaging_form.is_valid():
                messaging_form.save()
                messages.success(request, "Messaging settings updated successfully.")
                return redirect("messaging:settings")
            messages.error(request, "Please correct the errors in the Messaging section.")

        else:
            messages.error(request, "You may not have permission for that action.")

    context = {
        "staff": staff,
        "is_admin": staff.role == "admin",
        "profile_form": profile_form,
        "hospital_form": hospital_form,
        "messaging_form": messaging_form,
    }
    return render(request, "settings.html", context)
