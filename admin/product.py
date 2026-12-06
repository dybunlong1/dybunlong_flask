from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth_decorators import login_required, staff_required, current_user
from models import db, Product, ProductImage, Category
from upload_config import (
    save_uploaded_file,
    save_multiple_uploaded_files,
    delete_uploaded_file,
)

product_bp = Blueprint("admin_product", __name__, url_prefix="/admin/products")


def _is_ajax() -> bool:
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in (request.headers.get("Accept") or "")
    )


def _is_image_referenced_elsewhere(filename: str, exclude_product_id: int | None = None) -> bool:
    if not filename or filename == "no-profile.png":
        return True
    prod_q = Product.query.filter(Product.thumbnail == filename)
    if exclude_product_id is not None:
        prod_q = prod_q.filter(Product.id != exclude_product_id)
    if prod_q.first():
        return True
    img_q = ProductImage.query.filter(ProductImage.image_url == filename)
    if exclude_product_id is not None:
        img_q = img_q.filter(ProductImage.product_id != exclude_product_id)
    return img_q.first() is not None


def _collect_gallery_files():
    files = []
    for key in ("images", "images[]"):
        files.extend(request.files.getlist(key))
    return [f for f in files if f and getattr(f, "filename", "")]


@product_bp.route("")
@product_bp.route("/")
@login_required
@staff_required
def list_products():
    products_raw = Product.query.order_by(Product.id.desc()).all()
    products_data = []
    for p in products_raw:
        products_data.append(
            {
                "product": p,
                "category_name": p.category.name if p.category else "Uncategorized",
                "creator_name": p.owner.username if p.owner else "System",
                "image_count": len(p.images),
            }
        )
    return render_template("admin/products.html", products_data=products_data)


@product_bp.route("/<int:product_id>")
@login_required
@staff_required
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template("admin/product_detail.html", product=product)


@product_bp.route("/add", methods=["GET", "POST"])
@login_required
@staff_required
def add_product():
    categories = Category.query.order_by(Category.name.asc()).all()
    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        cost_raw = request.form.get("cost") or "0"
        price_raw = request.form.get("price") or ""
        stock_raw = request.form.get("stock") or "0"
        category_id = request.form.get("category_id", type=int)
        description = (request.form.get("description") or "").strip()

        if not title or not price_raw or not category_id:
            msg = "Title, price, and category are required."
            if _is_ajax():
                return jsonify({"success": False, "message": msg}), 400
            flash(msg, "danger")
            return render_template("admin/add_product.html", categories=categories)

        try:
            cost = float(cost_raw)
            price = float(price_raw)
            stock = max(0, int(stock_raw))
        except ValueError:
            msg = "Cost, price, and stock must be valid numbers."
            if _is_ajax():
                return jsonify({"success": False, "message": msg}), 400
            flash(msg, "danger")
            return render_template("admin/add_product.html", categories=categories)

        thumbnail_file = request.files.get("thumbnail")
        thumbnail_name = save_uploaded_file(thumbnail_file)

        gallery_files = _collect_gallery_files()
        saved_gallery = save_multiple_uploaded_files(gallery_files)

        if not thumbnail_name and saved_gallery:
            thumbnail_name = saved_gallery[0]

        product = Product(
            title=title,
            cost=cost,
            price=price,
            stock=stock,
            category_id=category_id,
            description=description,
            thumbnail=thumbnail_name,
            user_id=current_user.id,
        )
        db.session.add(product)
        db.session.flush()

        for img_name in saved_gallery:
            db.session.add(ProductImage(image_url=img_name, product_id=product.id))

        db.session.commit()

        msg = f"Product '{product.title}' created successfully."
        if _is_ajax():
            return jsonify(
                {
                    "success": True,
                    "message": msg,
                    "redirect_url": url_for("admin_product.list_products"),
                }
            )
        flash(msg, "success")
        return redirect(url_for("admin_product.list_products"))

    return render_template("admin/add_product.html", categories=categories)


@product_bp.route("/edit/<int:product_id>", methods=["GET", "POST"])
@login_required
@staff_required
def edit_product(product_id):
    product = Product.query.get_or_404(product_id)
    categories = Category.query.order_by(Category.name.asc()).all()

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        cost_raw = request.form.get("cost") or "0"
        price_raw = request.form.get("price") or ""
        stock_raw = request.form.get("stock") or "0"
        category_id = request.form.get("category_id", type=int)
        description = (request.form.get("description") or "").strip()

        if not title or not price_raw or not category_id:
            flash("Title, price, and category are required.", "danger")
            return render_template(
                "admin/edit_product.html", product=product, categories=categories
            )

        try:
            product.cost = float(cost_raw)
            product.price = float(price_raw)
            product.stock = max(0, int(stock_raw))
        except ValueError:
            flash("Cost, price, and stock must be valid numbers.", "danger")
            return render_template(
                "admin/edit_product.html", product=product, categories=categories
            )

        product.title = title
        product.category_id = category_id
        product.description = description

        new_thumb = save_uploaded_file(request.files.get("thumbnail"))
        if new_thumb:
            old_thumb = product.thumbnail
            product.thumbnail = new_thumb
            if old_thumb and not _is_image_referenced_elsewhere(old_thumb, exclude_product_id=product.id):
                # Check if old_thumb is still in product's gallery images
                still_in_gallery = any(img.image_url == old_thumb for img in product.images)
                if not still_in_gallery:
                    delete_uploaded_file(old_thumb)

        saved_gallery = save_multiple_uploaded_files(_collect_gallery_files())
        for img_name in saved_gallery:
            db.session.add(ProductImage(image_url=img_name, product_id=product.id))

        if not product.thumbnail and saved_gallery:
            product.thumbnail = saved_gallery[0]

        db.session.commit()
        flash(f"Product '{product.title}' updated successfully.", "success")
        return redirect(url_for("admin_product.list_products"))

    return render_template(
        "admin/edit_product.html", product=product, categories=categories
    )


@product_bp.route("/<int:product_id>/images/delete/<int:image_id>", methods=["POST"])
@login_required
@staff_required
def delete_product_image(product_id, image_id):
    product = Product.query.get_or_404(product_id)
    img = ProductImage.query.filter_by(id=image_id, product_id=product.id).first_or_404()
    filename = img.image_url

    db.session.delete(img)
    db.session.flush()

    if product.thumbnail == filename:
        remaining = [i.image_url for i in product.images if i.id != image_id]
        product.thumbnail = remaining[0] if remaining else None

    db.session.commit()

    if filename and not _is_image_referenced_elsewhere(filename):
        delete_uploaded_file(filename)

    if _is_ajax():
        return jsonify({"success": True, "message": "Gallery image deleted."})
    flash("Gallery image deleted.", "info")
    return redirect(url_for("admin_product.edit_product", product_id=product.id))


@product_bp.route("/delete/<int:product_id>", methods=["POST"])
@login_required
@staff_required
def delete_product(product_id):
    product = Product.query.get_or_404(product_id)
    files_to_check = []
    if product.thumbnail:
        files_to_check.append(product.thumbnail)
    for img in product.images:
        if img.image_url and img.image_url not in files_to_check:
            files_to_check.append(img.image_url)

    title = product.title
    db.session.delete(product)
    db.session.commit()

    for fname in files_to_check:
        if not _is_image_referenced_elsewhere(fname):
            delete_uploaded_file(fname)

    flash(f"Product '{title}' deleted.", "success")
    return redirect(url_for("admin_product.list_products"))
