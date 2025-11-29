from django.test import TestCase
from django.contrib.auth import get_user_model
from messaging.models import Hospital, Staff, Recipient
from messaging.forms import StaffCreationForm

class StaffFormTests(TestCase):
    def setUp(self):
        self.h = Hospital.objects.create(name="H1")
        self.user = get_user_model().objects.create_user("alice", password="pass")
        self.staff = Staff.objects.create(user=self.user, role="admin", hospital=self.h)

    def test_edit_username_allows_same_value(self):
        form = StaffCreationForm(
            data={"username": "alice", "password": "", "role": "admin"},
            editing_user_id=self.user.id,
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_create_requires_password(self):
        form = StaffCreationForm(data={"username": "bob", "password": "", "role": "staff"})
        self.assertFalse(form.is_valid())
        self.assertIn("password", form.errors)

class RecipientUniquenessTests(TestCase):
    def setUp(self):
        self.h1 = Hospital.objects.create(name="H1")
        self.h2 = Hospital.objects.create(name="H2")

    def test_unique_per_hospital(self):
        Recipient.objects.create(phone_number="+254700000001", hospital=self.h1, group="General")
        with self.assertRaises(Exception):
            # DB-level constraint should raise on duplicate in same hospital
            Recipient.objects.create(phone_number="+254700000001", hospital=self.h1, group="General")

        # Same number in a different hospital is allowed
        Recipient.objects.create(phone_number="+254700000001", hospital=self.h2, group="General")
