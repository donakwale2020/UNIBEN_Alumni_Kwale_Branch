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
        thrift_registration = ThriftMember.objects.create(
            association_member=eligible, full_name=eligible.full_name,
            phone=eligible.phone, bank_name="Test Bank", account_name="Approved Thrift Member",
            account_number="1234567890", proposed_monthly_amount="5000.00", status="ACTIVE"
        )
        ThriftCommitteeMember.objects.create(
            thrift_member=thrift_registration, role="MEMBER", active=True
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


class ThriftCommitteeAppointmentEligibilityTests(TestCase):
    def test_appointment_is_created_from_active_thrift_register_only(self):
        admin = get_user_model().objects.create_superuser(
            username="appointadmin", email="appoint@example.com", password="Admin-pass-123!"
        )
        association_only = Member.objects.create(
            full_name="Association Only Person", phone="08000000009", status="ACTIVE"
        )
        thrift_member = Member.objects.create(
            full_name="Approved Thrift Person", phone="08000000008", status="ACTIVE"
        )
        thrift_registration = ThriftMember.objects.create(
            association_member=thrift_member,
            full_name=thrift_member.full_name,
            phone=thrift_member.phone,
            bank_name="Test Bank",
            account_name=thrift_member.full_name,
            account_number="1234567891",
            proposed_monthly_amount="5000.00",
            status="ACTIVE",
        )
        self.client.force_login(admin)
        response = self.client.post(reverse("thrift_committee_manage"), {
            "action": "appoint",
            "thrift_member_id": str(thrift_registration.pk),
            "role": "CHAIRMAN",
        })
        self.assertRedirects(response, reverse("thrift_committee_manage"))
        appointment = ThriftCommitteeMember.objects.get(thrift_member=thrift_registration)
        self.assertEqual(appointment.role, "CHAIRMAN")
        self.assertTrue(appointment.active)
        self.assertIsNone(appointment.user_id)
        self.assertEqual(association_only.full_name, "Association Only Person")

    def test_unappointed_thrift_member_does_not_appear_in_login_dropdown(self):
        admin = get_user_model().objects.create_superuser(
            username="dropdownadmin", email="dropdown@example.com", password="Admin-pass-123!"
        )
        association_member = Member.objects.create(
            full_name="Thrift Applicant Not Appointed", phone="08000000007", status="ACTIVE"
        )
        ThriftMember.objects.create(
            association_member=association_member,
            full_name=association_member.full_name,
            phone=association_member.phone,
            bank_name="Test Bank",
            account_name=association_member.full_name,
            account_number="1234567892",
            proposed_monthly_amount="5000.00",
            status="ACTIVE",
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("thrift_committee_manage"))
        self.assertContains(response, "Thrift Applicant Not Appointed")
        # It is visible in the appointment picker, but not as an appointee
        # in the Create Committee Login dropdown.
        self.assertContains(response, "No appointed members are awaiting committee login")

class ThriftCommitteeRetentionAndUsernameTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="thriftflowadmin", email="flowadmin@example.com", password="Admin-pass-123!"
        )
        self.client.force_login(self.admin)

    def make_thrift_person(self, name, phone):
        member = Member.objects.create(full_name=name, phone=phone, status="ACTIVE")
        return ThriftMember.objects.create(
            association_member=member, full_name=name, phone=phone,
            bank_name="Test Bank", account_name=name, account_number=phone[-10:],
            proposed_monthly_amount="5000.00", status="ACTIVE",
        )

    def create_login(self, appointment, expected_username):
        response = self.client.post(reverse("thrift_committee_manage"), {
            "action": "create_committee_login", "appointment_id": str(appointment.pk),
            "password1": "Secure-Committee-123!", "password2": "Secure-Committee-123!",
        })
        self.assertRedirects(response, reverse("thrift_committee_manage"))
        appointment.refresh_from_db()
        self.assertIsNotNone(appointment.user_id)
        self.assertEqual(appointment.user.username, expected_username)

    def test_committee_member_usernames_are_sequential(self):
        first = self.make_thrift_person("First Thrift Appointee", "08000000011")
        second = self.make_thrift_person("Second Thrift Appointee", "08000000012")
        first_appointment = ThriftCommitteeMember.objects.create(thrift_member=first, role="MEMBER")
        second_appointment = ThriftCommitteeMember.objects.create(thrift_member=second, role="MEMBER")
        self.create_login(first_appointment, "member1")
        self.create_login(second_appointment, "member2")

    def test_chairman_and_secretary_usernames_are_role_based(self):
        chairman = self.make_thrift_person("Thrift Chairman Person", "08000000013")
        secretary = self.make_thrift_person("Thrift Secretary Person", "08000000014")
        chairman_appointment = ThriftCommitteeMember.objects.create(thrift_member=chairman, role="CHAIRMAN")
        secretary_appointment = ThriftCommitteeMember.objects.create(thrift_member=secretary, role="SECRETARY")
        self.create_login(chairman_appointment, "chairman")
        self.create_login(secretary_appointment, "secretary")

    def test_previous_chairman_is_retained_as_active_committee_member(self):
        previous = self.make_thrift_person("Previous Chairman", "08000000015")
        replacement = self.make_thrift_person("Replacement Chairman", "08000000016")
        previous_appointment = ThriftCommitteeMember.objects.create(thrift_member=previous, role="CHAIRMAN", active=True)
        response = self.client.post(reverse("thrift_committee_manage"), {
            "action": "appoint", "thrift_member_id": str(replacement.pk), "role": "CHAIRMAN",
        })
        self.assertRedirects(response, reverse("thrift_committee_manage"))
        previous_appointment.refresh_from_db()
        self.assertTrue(previous_appointment.active)
        self.assertEqual(previous_appointment.role, "MEMBER")
        self.assertTrue(ThriftMember.objects.filter(pk=previous.pk, status="ACTIVE").exists())
        self.assertTrue(ThriftCommitteeMember.objects.filter(thrift_member=replacement, role="CHAIRMAN", active=True).exists())
