"""
accounts.middleware
====================
Forces a patient logged in with a receptionist-issued temporary password
(User.must_change_password) to set their own password before they can reach
any other page. Runs after AuthenticationMiddleware so request.user is
resolved.
"""
from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import translation

EXEMPT_PATH_NAMES = {
    'accounts:change_password',
    'accounts:logout',
}


class ForcePasswordChangeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user and user.is_authenticated and getattr(user, 'must_change_password', False):
            exempt_urls = {reverse(name) for name in EXEMPT_PATH_NAMES}
            # Also allow static/media so the page doesn't break visually.
            if request.path not in exempt_urls and not request.path.startswith('/static/') \
                    and not request.path.startswith('/media/'):
                return redirect('accounts:change_password')
        return self.get_response(request)


class ActivatePreferredLanguageMiddleware:
    """Makes the whole UI — not just the AI chat assistant's own questions
    (chatassistant.bot_logic, keyed off Visit.language) — follow the
    *logged-in user's* saved preferred_language on every request.

    Django's own {% trans %} tags (the "Voice on" toggle, "Type your
    answer...", the page title, etc.) take their language from
    LocaleMiddleware, which reads a cookie/session — not from
    User.preferred_language. That cookie is only ever written inside
    accounts.views.login_view, when someone actively uses the language
    switcher on the login page before typing their password. Three of
    this app's most common ways to get logged in never go through that
    code at all: patient self-registration (auto-login), the
    receptionist-assisted "credentials slip" flow, and scanning the
    QR-login slip (accounts.views.qr_login) — so those patients kept
    seeing English chrome around a chatbot that was otherwise correctly
    speaking their chosen language.

    Runs after AuthenticationMiddleware (needs request.user resolved)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        preferred = getattr(user, 'preferred_language', None) if user and user.is_authenticated else None

        if preferred and translation.get_language() != preferred:
            translation.activate(preferred)
            request.LANGUAGE_CODE = translation.get_language()

        response = self.get_response(request)

        if preferred and request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME) != preferred:
            response.set_cookie(settings.LANGUAGE_COOKIE_NAME, preferred)

        return response
