from django.contrib.auth import views as auth_views
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path, reverse_lazy

from Management_Team import views

urlpatterns = [
    path("sign-up/", views.sign_up, name="sign-up"),
    path(
        "login/",
        LoginView.as_view(template_name="accounts/login.html", redirect_authenticated_user=True),
        name="login",
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("activate/<str:uidb64>/<str:token>/", views.activate_account, name="activate_account"),
    path("profile/", views.profile, name="profile"),
    path(
        "password/change/",
        auth_views.PasswordChangeView.as_view(
            template_name="accounts/form.html",
            success_url=reverse_lazy("password_change_done"),
            extra_context={"heading": "Change password", "button": "Save"},
        ),
        name="password_change",
    ),
    path("password/change/done/", views.password_changed, name="password_change_done"),
    path(
        "password/reset/",
        auth_views.PasswordResetView.as_view(
            template_name="accounts/form.html",
            email_template_name="accounts/password_reset_email.txt",
            subject_template_name="accounts/password_reset_subject.txt",
            extra_context={"heading": "Forgot your password?", "button": "Send me a link"},
        ),
        name="password_reset",
    ),
    path("password/reset/sent/", views.reset_sent, name="password_reset_done"),
    path(
        "password/reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/form.html",
            extra_context={"heading": "New password", "button": "Save"},
        ),
        name="password_reset_confirm",
    ),
    path("password/reset/done/", views.reset_done, name="password_reset_complete"),
]
