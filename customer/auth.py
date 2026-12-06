from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from sqlalchemy import or_
from extensions import limiter
from models import db, User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("60 per minute")
def login():
    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        next_url = (request.form.get("next") or request.args.get("next") or "").strip()

        if not identifier or not password:
            flash("Please enter your username/email and password.", "danger")
            return render_template("customer/share/login.html", next_url=next_url)

        user = User.query.filter(
            or_(User.username == identifier, User.email == identifier)
        ).first()

        if user and user.check_password(password):
            session.clear()
            session["user_id"] = user.id
            session["username"] = user.username
            session["email"] = user.email
            session["role"] = user.role
            session["profile_image"] = user.profile_image or "no-profile.png"

            flash(f"Welcome back, {user.username}!", "success")

            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            if user.can_access_admin():
                return redirect(url_for("admin_dashboard.admin_dashboard"))
            return redirect(url_for("customer.home"))

        flash("Invalid username/email or password.", "danger")
        return render_template("customer/share/login.html", next_url=next_url)

    next_url = (request.args.get("next") or "").strip()
    return render_template("customer/share/login.html", next_url=next_url)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not username or not email or not password or not confirm_password:
            flash("All fields are required.", "danger")
            return render_template("customer/share/register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("customer/share/register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("customer/share/register.html")

        if User.query.filter_by(username=username).first():
            flash("Username is already taken.", "danger")
            return render_template("customer/share/register.html")

        if User.query.filter_by(email=email).first():
            flash("Email is already registered.", "danger")
            return render_template("customer/share/register.html")

        new_user = User(
            username=username,
            email=email,
            role="user",
            profile_image="no-profile.png",
        )
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()

        flash("Account created successfully! Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("customer/share/register.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
