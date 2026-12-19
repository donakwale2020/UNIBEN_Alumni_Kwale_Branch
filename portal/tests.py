from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Member, Payment, ThriftMember, ThriftCommitteeMember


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



class ThriftCommitteeAccountSettingsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="thriftmember", password="Old-pass-123!")
        self.member = Member.objects.create(
            user=self.user, full_name="Thrift Committee Member",
            phone="08000000000", status="ACTIVE"
        )
        ThriftCommitteeMember.objects.create(user=self.user, role="MEMBER", active=True)

    def test_committee_member_can_change_username(self):
        self.client.login(username="thriftmember", password="Old-pass-123!")
        response = self.client.post(reverse("thrift_account_settings"), {
            "action": "change_username", "new_username": "newthriftname"
        })
        self.assertRedirects(response, reverse("thrift_account_settings"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "newthriftname")

    def test_committee_member_can_change_password_and_remains_logged_in(self):
        self.client.login(username="thriftmember", password="Old-pass-123!")
        response = self.client.post(reverse("thrift_account_settings"), {
            "action": "change_password",
            "old_password": "Old-pass-123!",
            "new_password1": "New-secure-pass-456!",
            "new_password2": "New-secure-pass-456!",
        })
        self.assertRedirects(response, reverse("thrift_account_settings"))
        self.assertTrue(get_user_model().objects.get(pk=self.user.pk).check_password("New-secure-pass-456!"))
        dashboard_response = self.client.get(reverse("thrift_dashboard"))
        self.assertEqual(dashboard_response.status_code, 200)

    def test_non_committee_member_cannot_open_account_settings(self):
        self.user.thrift_committee_role.active = False
        self.user.thrift_committee_role.save()
        self.client.login(username="thriftmember", password="Old-pass-123!")
        response = self.client.get(reverse("thrift_account_settings"))
        self.assertEqual(response.status_code, 403)

    def test_create_committee_login_dropdown_only_lists_active_thrift_members(self):
        eligible = Member.objects.create(
            full_name="Approved Thrift Member", phone="08000000001", status="ACTIVE"
        )
        ThriftMember.objects.create(
            association_member=eligible, full_name=eligible.full_name,
            phone=eligible.phone, bank_name="Test Bank", account_name="Approved Thrift Member",
            account_number="1234567890", proposed_monthly_amount="5000.00", status="ACTIVE"
        )
        not_thrift = Member.objects.create(
            full_name="Ordinary Association Member", phone="08000000002", status="ACTIVE"
        )
        admin = get_user_model().objects.create_superuser(
            username="thriftadmin", email="admin@example.com", password="Admin-pass-123!"
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("thrift_committee_manage"))
        self.assertContains(response, "Approved Thrift Member")
        self.assertNotContains(response, "Ordinary Association Member")
