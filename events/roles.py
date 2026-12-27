from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

ADMIN = "Admin"
ORGANIZER = "Organizer"
PARTICIPANT = "Participant"


def _in_group(user, *names):
    return user.is_authenticated and user.groups.filter(name__in=names).exists()


def is_admin(user):
    return user.is_superuser or _in_group(user, ADMIN)


def is_organizer(user):
    return user.is_superuser or _in_group(user, ADMIN, ORGANIZER)


def can_manage(user, event):
    """Organizers manage their own events, admins manage all of them."""
    if event.organizer_id and event.organizer_id == user.pk:
        return is_organizer(user)
    return is_admin(user)


def _required(allowed):
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not allowed(request.user):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


admin_required = _required(is_admin)
organizer_required = _required(is_organizer)


def roles(request):
    """Template context: what the navigation may show."""
    user = getattr(request, "user", None)
    return {
        "is_admin": bool(user and is_admin(user)),
        "is_organizer": bool(user and is_organizer(user)),
    }
