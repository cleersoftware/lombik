from functools import wraps

from flask import abort, g, request, url_for

from application.flash import Flash
from application.responses import redirect_to


def login_required(view):
    """Only logged-in users. Others are sent to the login page and brought back after."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if not g.user:
            Flash.warning("Please log in to continue.")
            return redirect_to(url_for("auth_bp.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapper


def roles_required(*roles):
    """Only users with one of these roles, e.g. @roles_required("admin", "superuser")."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if g.user.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapper

    return decorator


admin_required = roles_required("admin", "superuser")
