from flask import Blueprint, render_template, request, redirect, url_for, flash
from auth_decorators import login_required, staff_required
from models import db, Category
from upload_config import save_uploaded_file, delete_uploaded_file

category_bp = Blueprint("admin_category", __name__, url_prefix="/admin/categories")


@category_bp.route("")
@category_bp.route("/")
@login_required
@staff_required
def list_categories():
    categories_raw = Category.query.order_by(Category.id.desc()).all()
    categories_data = [
        {"category": c, "product_count": len(c.products)} for c in categories_raw
    ]
    return render_template("admin/categories.html", categories_data=categories_data)


@category_bp.route("/add", methods=["GET", "POST"])
@login_required
@staff_required
def add_category():
    if request.method == "POST":
        name = (request.form.get("category_name") or "").strip()
        description = (request.form.get("description") or "").strip()

        if not name:
            flash("Category name is required.", "danger")
            return render_template("admin/add_category.html")

        if Category.query.filter(Category.name.ilike(name)).first():
            flash(f"Category '{name}' already exists.", "danger")
            return render_template("admin/add_category.html")

        image_name = save_uploaded_file(request.files.get("image"))
        category = Category(name=name, description=description, image=image_name)
        db.session.add(category)
        db.session.commit()

        flash(f"Category '{category.name}' created successfully.", "success")
        return redirect(url_for("admin_category.list_categories"))

    return render_template("admin/add_category.html")


@category_bp.route("/edit/<int:category_id>", methods=["GET", "POST"])
@login_required
@staff_required
def edit_category(category_id):
    category = Category.query.get_or_404(category_id)
    if request.method == "POST":
        name = (request.form.get("category_name") or "").strip()
        description = (request.form.get("description") or "").strip()

        if not name:
            flash("Category name is required.", "danger")
            return render_template("admin/edit_category.html", category=category)

        existing = Category.query.filter(
            Category.name.ilike(name), Category.id != category.id
        ).first()
        if existing:
            flash(f"Category '{name}' already exists.", "danger")
            return render_template("admin/edit_category.html", category=category)

        category.name = name
        category.description = description

        new_image = save_uploaded_file(request.files.get("image"))
        if new_image:
            old_image = category.image
            category.image = new_image
            if old_image:
                delete_uploaded_file(old_image)

        db.session.commit()
        flash(f"Category '{category.name}' updated successfully.", "success")
        return redirect(url_for("admin_category.list_categories"))

    return render_template("admin/edit_category.html", category=category)


@category_bp.route("/delete/<int:category_id>", methods=["POST"])
@login_required
@staff_required
def delete_category(category_id):
    category = Category.query.get_or_404(category_id)
    if len(category.products) > 0:
        flash(
            f"Cannot delete '{category.name}' because it still has {len(category.products)} product(s).",
            "danger",
        )
        return redirect(url_for("admin_category.list_categories"))

    old_image = category.image
    name = category.name
    db.session.delete(category)
    db.session.commit()

    if old_image:
        delete_uploaded_file(old_image)

    flash(f"Category '{name}' deleted.", "success")
    return redirect(url_for("admin_category.list_categories"))
