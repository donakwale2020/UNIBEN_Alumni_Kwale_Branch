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
    """Defensive password-reset endpoint.

    Keep the public response generic, log the full server-side traceback, and
    prevent an exception during POST processing from becoming a blank HTTP 500.
    """
    template_name = "portal/password_reset.html"
    email_template_name = "portal/password_reset_email.html"
    subject_template_name = "portal/password_reset_subject.txt"
    success_url = "/password/reset/done/"

    def _safe_failure_response(self, form=None):
        message = (
            "We could not process your password-reset request at this time. "
            "Please try again later or contact the Alumni administrator."
        )
        if form is not None:
            try:
                form.add_error(None, message)
                return self.render_to_response(self.get_context_data(form=form), status=503)
            except Exception:
                logger.exception("Could not render password-reset failure page")
        # Last-resort response: do not invoke templates or database-backed
        # context processors while handling an already-failing request.
        from django.http import HttpResponse
        return HttpResponse(
            "<!doctype html><html><head><title>Password reset unavailable</title>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "</head><body><h2>Password reset temporarily unavailable</h2>"
            "<p>Please try again later or contact the Alumni administrator.</p>"
            "<p><a href='/password/reset/'>Return to password reset</a></p>"
            "</body></html>",
            status=503,
            content_type="text/html; charset=utf-8",
        )

    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except Exception:
            logger.exception(
                "Unhandled password-reset endpoint failure (method=%s, path=%s)",
                request.method,
                request.path,
            )
            if request.method == "POST":
                return self._safe_failure_response()
            raise

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
            logger.info("Password-reset request processed; delivery depends on configured email backend")
            return response
        except Exception:
            logger.exception("Password-reset form processing or email delivery failed")
            return self._safe_failure_response(form)
