from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Member, Payment


class MemberDashboardPaymentTests(TestCase):
    def test_member_dashboard_shows_own_recent_payment_and_status(self):
        user = get_user_model().objects.create_user(username="member1", password="test-pass-123")
        member = Member.objects.create(user=user, full_name="Test Member", phone="08000000000", status="ACTIVE")
        Payment.objects.create(
            member=member,
            reference="TEST-PAYMENT-001",
            amount="2000.00",
            payment_method="BANK",
            channel="BANK_TRANSFER",
            status="REVIEW",
        )
        self.client.login(username="member1", password="test-pass-123")

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Recent Payments")
        self.assertContains(response, "TEST-PAYMENT-001")
        self.assertContains(response, "Awaiting bank verification")

    def test_member_dashboard_does_not_show_another_members_payment(self):
        user = get_user_model().objects.create_user(username="member1", password="test-pass-123")
        member = Member.objects.create(user=user, full_name="Test Member", phone="08000000000", status="ACTIVE")
        other_user = get_user_model().objects.create_user(username="member2", password="test-pass-123")
        other_member = Member.objects.create(user=other_user, full_name="Other Member", phone="08000000001", status="ACTIVE")
        Payment.objects.create(member=other_member, reference="PRIVATE-OTHER-PAYMENT", amount="5000.00")
        self.client.login(username="member1", password="test-pass-123")

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "PRIVATE-OTHER-PAYMENT")
