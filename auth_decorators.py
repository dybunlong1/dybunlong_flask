from functools import wraps
from flask import session, redirect, url_for, flash, request, g
from werkzeug.local import LocalProxy
from models import db, User


def _get_current_user():
    if not hasattr(g, "_current_user"):
        user_id = session.get("user_id")
        if user_id is not None:
            g._current_user = db.session.get(User, user_id)
        else:
            g._current_user = None
    return g._current_user


current_user = LocalProxy(_get_current_user)


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id") or current_user is None:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return f(*args, **kwargs)

    return decorated_function


def staff_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id") or current_user is None:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        if not current_user.can_access_admin():
            flash("You do not have permission to access the admin area.", "danger")
            return redirect(url_for("customer.home"))
        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id") or current_user is None:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        if not current_user.is_admin():
            flash("Administrator privileges are required.", "danger")
            if current_user.can_access_admin():
                return redirect(url_for("admin_dashboard.admin_dashboard"))
            return redirect(url_for("customer.home"))
        return f(*args, **kwargs)

    return decorated_function


def role_required(*allowed_roles):
    normalized = [r.lower() for r in allowed_roles]

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not session.get("user_id") or current_user is None:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if (current_user.role or "").lower() not in normalized:
                flash("You do not have the required role for this action.", "danger")
                if current_user.can_access_admin():
                    return redirect(url_for("admin_dashboard.admin_dashboard"))
                return redirect(url_for("customer.home"))
            return f(*args, **kwargs)

        return decorated_function

    return decorator
