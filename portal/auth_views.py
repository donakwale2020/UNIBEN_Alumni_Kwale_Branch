"""Hardened member login view.

Only same-host redirect targets are accepted after authentication.
"""
from django.contrib.auth import views as auth_views
from django.shortcuts import resolve_url
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator


@method_decorator(never_cache, name="dispatch")
class SafeLoginView(auth_views.LoginView):
    template_name = "portal/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        candidate = self.get_redirect_url()
        if candidate and url_has_allowed_host_and_scheme(
            url=candidate,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return candidate
        return resolve_url(self.get_default_redirect_url())


import logging

logger = logging.getLogger(__name__)


class SafePasswordResetView(auth_views.PasswordResetView):
    """Send password-reset email without turning provider failures into HTTP 500.

    Django's default flow intentionally gives the same success response for
    registered and unregistered addresses. If delivery itself fails, return
    the form with a generic, actionable error and log the real traceback for
    the administrator (never expose SMTP credentials or provider details).
    """
    template_name = "portal/password_reset.html"
    email_template_name = "portal/password_reset_email.html"
    subject_template_name = "portal/password_reset_subject.txt"
    success_url = "/password/reset/done/"

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except Exception:
            logger.exception("Password reset email delivery failed")
            form.add_error(
                None,
                "We could not send the password-reset email at this time. "
                "Please try again later or contact the Alumni administrator."
            )
            return self.form_invalid(form)
