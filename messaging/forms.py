from django import forms
from django.contrib.auth.models import User
from .models import Staff, Recipient, MessagingSettings, Hospital, AccessRequest
from .utils.initial_data import DEFAULTS  # categories come from code, not DB


def _group_choices():
    return Recipient._meta.get_field("group").choices or []


def _group_map():
    return {label.lower(): label for (label, _pretty) in _group_choices()}


def normalize_group(value: str | None):
    if not value:
        return None
    return _group_map().get(str(value).strip().lower())


# ---------------- Existing Forms ---------------- #

class StaffCreationForm(forms.Form):
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput, required=False)
    role = forms.ChoiceField(choices=Staff.ROLE_CHOICES)

    def __init__(self, *args, editing_user_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.editing_user_id = editing_user_id

    def clean_username(self):
        username = self.cleaned_data['username']
        qs = User.objects.filter(username=username)
        if self.editing_user_id:
            qs = qs.exclude(id=self.editing_user_id)
        if qs.exists():
            raise forms.ValidationError("Username already taken")
        return username

    def clean(self):
        cleaned = super().clean()
        if not self.editing_user_id and not cleaned.get("password"):
            self.add_error("password", "Password is required when creating a user.")
        return cleaned


class RecipientForm(forms.ModelForm):
    class Meta:
        model = Recipient
        fields = ['phone_number', 'name', 'note', 'group']


class MessageForm(forms.Form):
    MAX_SMS_CHARS = 160

    category = forms.ChoiceField(choices=(), required=True)
    message = forms.CharField(
        max_length=MAX_SMS_CHARS,
        required=True,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "maxlength": MAX_SMS_CHARS,
                "placeholder": "Type your message… (160 characters max)",
                "class": "w-full rounded border border-gray-300 p-2",
            }
        ),
    )
    recipients = forms.ModelMultipleChoiceField(
        queryset=Recipient.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        required=True,
    )

    def __init__(self, hospital, *args, group=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].choices = [('', '---------')] + [(name, name) for name in DEFAULTS]
        qs = Recipient.objects.filter(hospital=hospital)
        norm = normalize_group(group)
        if norm:
            qs = qs.filter(group=norm)
        self.fields['recipients'].queryset = qs.order_by('name', 'phone_number')


# ---------------- Settings Forms ---------------- #

class ProfileSettingsForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'placeholder': 'New password',
            'class': 'w-full rounded border border-gray-300 p-2',
            'id': 'id_profile_password',
        }),
        required=False
    )

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'w-full rounded border border-gray-300 p-2'}),
            'last_name': forms.TextInput(attrs={'class': 'w-full rounded border border-gray-300 p-2'}),
            'email': forms.EmailInput(attrs={'class': 'w-full rounded border border-gray-300 p-2'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True
        self.fields['email'].required = True

    def clean_first_name(self):
        v = (self.cleaned_data.get('first_name') or '').strip()
        if not v:
            raise forms.ValidationError("First name is required.")
        return v

    def clean_last_name(self):
        v = (self.cleaned_data.get('last_name') or '').strip()
        if not v:
            raise forms.ValidationError("Last name is required.")
        return v

    def clean_email(self):
        v = (self.cleaned_data.get('email') or '').strip()
        if not v:
            raise forms.ValidationError("Email is required.")
        return v

    def save(self, commit=True):
        user = super().save(commit=False)
        pwd = (self.cleaned_data.get('password') or '').strip()
        if pwd:
            user.set_password(pwd)
            self._password_changed = True
        else:
            self._password_changed = False
        if commit:
            user.save()
        return user

    @property
    def password_changed(self) -> bool:
        return getattr(self, "_password_changed", False)


class HospitalSettingsForm(forms.ModelForm):
    class Meta:
        model = Hospital
        fields = ['contact_email', 'contact_phone']
        widgets = {
            'contact_email': forms.EmailInput(attrs={'class': 'w-full rounded border border-gray-300 p-2'}),
            'contact_phone': forms.TextInput(attrs={'class': 'w-full rounded border border-gray-300 p-2'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['contact_email'].required = True
        self.fields['contact_phone'].required = True

    def clean_contact_email(self):
        v = (self.cleaned_data.get('contact_email') or '').strip()
        if not v:
            raise forms.ValidationError("Contact email is required.")
        return v

    def clean_contact_phone(self):
        v = (self.cleaned_data.get('contact_phone') or '').strip()
        if not v:
            raise forms.ValidationError("Contact phone is required.")
        return v


class MessagingSettingsForm(forms.ModelForm):
    class Meta:
        model = MessagingSettings
        fields = ['provider', 'api_key', 'sender_id']
        widgets = {
            'provider': forms.Select(attrs={'class': 'w-full rounded border border-gray-300 p-2'}),
            'api_key': forms.TextInput(attrs={'class': 'w-full rounded border border-gray-300 p-2'}),
            'sender_id': forms.TextInput(attrs={'class': 'w-full rounded border border-gray-300 p-2'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in ['provider', 'api_key', 'sender_id']:
            self.fields[f].required = True

    def clean_api_key(self):
        v = (self.cleaned_data.get('api_key') or '').strip()
        if not v:
            raise forms.ValidationError("API key is required.")
        return v

    def clean_sender_id(self):
        v = (self.cleaned_data.get('sender_id') or '').strip()
        if not v:
            raise forms.ValidationError("Sender ID is required.")
        return v

# ---------- Public Register form (lead capture) ----------
class AccessRequestForm(forms.ModelForm):
    class Meta:
        model = AccessRequest
        fields = [
            "org_name", "contact_name", "work_email", "phone",
            "use_case", "volume_estimate", "notes", "consent",
        ]
        widgets = {
            "org_name": forms.TextInput(attrs={
                "class": "w-full rounded border border-gray-300 p-2", "id": "org_name"
            }),
            "contact_name": forms.TextInput(attrs={
                "class": "w-full rounded border border-gray-300 p-2", "id": "contact_name"
            }),
            "work_email": forms.EmailInput(attrs={
                "class": "w-full rounded border border-gray-300 p-2", "id": "work_email"
            }),
            "phone": forms.TextInput(attrs={
                "class": "w-full rounded border border-gray-300 p-2", "id": "phone"
            }),
            # IMPORTANT: keep IDs stable for JS review step
            "use_case": forms.Select(attrs={
                "class": "w-full rounded border border-gray-300 p-2", "id": "use_case"
            }),
            "volume_estimate": forms.Select(attrs={
                "class": "w-full rounded border border-gray-300 p-2", "id": "volume_estimate"
            }),
            "notes": forms.Textarea(attrs={
                "class": "w-full rounded border border-gray-300 p-2", "rows": 3, "id": "notes"
            }),
            "consent": forms.CheckboxInput(attrs={
                "class": "h-4 w-4 text-indigo-600 border-gray-300 rounded", "id": "consent"
            }),
        }

    def clean_consent(self):
        v = self.cleaned_data.get("consent")
        if not v:
            raise forms.ValidationError("Please agree to be contacted.")
        return v
