from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import urlsafe_base64_decode

from events import emails
from events.roles import PARTICIPANT
from Management_Team.forms import ProfileForm, SignUpForm


def sign_up(request):
    form = SignUpForm(request.POST or None)
    if form.is_valid():
        with transaction.atomic():
            form.instance.is_active = not settings.ACTIVATE_BY_EMAIL
            user = form.save()
            user.groups.add(Group.objects.get_or_create(name=PARTICIPANT)[0])
        if user.is_active:
            messages.success(request, "Your account is ready. Log in to continue.")
        elif emails.activate_account(user):
            messages.success(request, "Check your email for a link to activate your account.")
        else:
            user.delete()
            messages.error(request, "We could not send the activation email. Please try later.")
            return redirect("sign-up")
        return redirect("login")
    return render(request, "accounts/sign_up.html", {"form": form})


def activate_account(request, uidb64, token):
    try:
        user = User.objects.get(pk=urlsafe_base64_decode(uidb64).decode())
    except (ValueError, OverflowError, User.DoesNotExist):
        user = None
    if user is None or not default_token_generator.check_token(user, token):
        messages.error(request, "This activation link is invalid or was already used.")
        return redirect("home")
    # Changing last_login makes the link stop working.
    user.is_active = True
    user.last_login = user.date_joined
    user.save(update_fields=["is_active", "last_login"])
    messages.success(request, "Your account is active. Log in to continue.")
    return redirect("login")


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile is saved.")
        return redirect("profile")
    return render(request, "accounts/profile.html", {"form": form})


@login_required
def password_changed(request):
    messages.success(request, "Your password is changed.")
    return redirect("profile")


def reset_sent(request):
    # The same answer for every address, so nobody can find out who has an account.
    messages.success(request, "If there is an account with this email, we sent a link to it.")
    return redirect("login")


def reset_done(request):
    messages.success(request, "Your new password is saved. Log in with it.")
    return redirect("login")
