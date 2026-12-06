from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from auth_decorators import login_required, admin_required, current_user
from models import db, User
from upload_config import save_uploaded_file, delete_uploaded_file

user_bp = Blueprint("admin_user", __name__, url_prefix="/admin/users")


@user_bp.route("")
@user_bp.route("/")
@login_required
@admin_required
def list_users():
    users = User.query.order_by(User.id.desc()).all()
    return render_template("admin/users.html", users=users)


@user_bp.route("/<int:user_id>")
@login_required
@admin_required
def user_detail(user_id):
    user = User.query.get_or_404(user_id)
    return render_template("admin/user_detail.html", user=user)


@user_bp.route("/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_user():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        phone_number = (request.form.get("phone_number") or "").strip()
        role = (request.form.get("role") or "user").strip().lower()

        if not username or not email or not password:
            flash("Username, email, and password are required.", "danger")
            return render_template("admin/add_user.html")

        if User.query.filter_by(username=username).first():
            flash("Username is already taken.", "danger")
            return render_template("admin/add_user.html")

        if User.query.filter_by(email=email).first():
            flash("Email is already registered.", "danger")
            return render_template("admin/add_user.html")

        profile_image = save_uploaded_file(request.files.get("profile")) or "no-profile.png"

        user = User(
            username=username,
            email=email,
            phone_number=phone_number,
            role=role if role in ("admin", "staff", "editor", "user") else "user",
            profile_image=profile_image,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash(f"User '{user.username}' created successfully.", "success")
        return redirect(url_for("admin_user.list_users"))

    return render_template("admin/add_user.html")


@user_bp.route("/edit/<int:user_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        phone_number = (request.form.get("phone_number") or "").strip()
        role = (request.form.get("role") or user.role).strip().lower()

        if not username or not email:
            flash("Username and email are required.", "danger")
            return render_template("admin/edit_user.html", user=user)

        if User.query.filter(User.username == username, User.id != user.id).first():
            flash("Username is already taken.", "danger")
            return render_template("admin/edit_user.html", user=user)

        if User.query.filter(User.email == email, User.id != user.id).first():
            flash("Email is already registered.", "danger")
            return render_template("admin/edit_user.html", user=user)

        user.username = username
        user.email = email
        user.phone_number = phone_number
        if role in ("admin", "staff", "editor", "user"):
            user.role = role

        if password.strip():
            user.set_password(password)

        new_profile = save_uploaded_file(request.files.get("profile"))
        if new_profile:
            old_profile = user.profile_image
            user.profile_image = new_profile
            if old_profile and old_profile != "no-profile.png":
                delete_uploaded_file(old_profile)

        db.session.commit()

        if current_user and current_user.id == user.id:
            session["username"] = user.username
            session["email"] = user.email
            session["role"] = user.role
            session["profile_image"] = user.profile_image or "no-profile.png"

        flash(f"User '{user.username}' updated successfully.", "success")
        return redirect(url_for("admin_user.list_users"))

    return render_template("admin/edit_user.html", user=user)


@user_bp.route("/delete/<int:user_id>", methods=["POST"])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if current_user and current_user.id == user.id:
        flash("You cannot delete your own logged-in account.", "danger")
        return redirect(url_for("admin_user.list_users"))

    old_profile = user.profile_image
    username = user.username
    db.session.delete(user)
    db.session.commit()

    if old_profile and old_profile != "no-profile.png":
        delete_uploaded_file(old_profile)

    flash(f"User '{username}' deleted.", "success")
    return redirect(url_for("admin_user.list_users"))
