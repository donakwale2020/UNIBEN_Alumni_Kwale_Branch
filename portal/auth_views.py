"""Safe authentication views, including defensive password-reset handling."""
import logging

from django.contrib.auth import views as auth_views
from django.http import HttpResponse
from django.shortcuts import resolve_url
from django.conf import settings
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator

logger = logging.getLogger(__name__)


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


@method_decorator(never_cache, name="dispatch")
class SafePasswordResetView(auth_views.PasswordResetView):
    """Run Django's standard reset workflow but never leak SMTP/DB errors.

    All exceptions are logged with traceback for Railway diagnostics. If a
    database-backed context processor also fails while rendering the branded
    error page, return a small self-contained response that needs no template.
    """
    template_name = "portal/password_reset.html"
    email_template_name = "portal/password_reset_email.html"
    subject_template_name = "portal/password_reset_subject.txt"
    success_url = "/password/reset/done/"

    def _failure_response(self, form=None):
        message = (
            "We could not process your password-reset request at this time. "
            "Please try again later or contact the Alumni administrator."
        )
        if form is not None:
            try:
                form.add_error(None, message)
                return self.render_to_response(
                    self.get_context_data(form=form), status=503
                )
            except Exception:
                logger.exception(
                    "Password-reset error page rendering failed; returning fallback response"
                )
        return HttpResponse(
            "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Password reset unavailable</title></head><body>"
            "<main style='max-width:620px;margin:3rem auto;padding:1rem;font-family:Arial,sans-serif'>"
            "<h2>Password reset temporarily unavailable</h2>"
            "<p>We could not process your request. Please try again later or contact the Alumni administrator.</p>"
            "<p><a href='/password/reset/'>Return to password reset</a></p>"
            "</main></body></html>",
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
                return self._failure_response()
            raise

    def form_valid(self, form):
        # Do not log the submitted email address or any reset token.
        logger.info(
            "Password-reset POST accepted; starting Django reset email workflow "
            "(backend=%s, timeout=%s)",
            getattr(settings, "EMAIL_BACKEND", "unknown"),
            getattr(settings, "EMAIL_TIMEOUT", "default"),
        )
        try:
            response = super().form_valid(form)
            logger.info(
                "Password-reset request processed; email delivery depends on configured backend"
            )
            return response
        except Exception:
            logger.exception("Password-reset form processing or email delivery failed")
            return self._failure_response(form)
