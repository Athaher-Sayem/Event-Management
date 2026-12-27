from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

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
]
