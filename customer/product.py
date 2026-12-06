import html
import json
import os
import requests
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    make_response,
)
from sqlalchemy import or_
from auth_decorators import current_user
from models import db, Category, Product

customer_bp = Blueprint("customer", __name__)

CART_COOKIE_MAX_AGE = 7 * 24 * 60 * 60
WISHLIST_COOKIE_MAX_AGE = 30 * 24 * 60 * 60


def _is_ajax() -> bool:
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in (request.headers.get("Accept") or "")
        or request.is_json
    )


def get_cart_from_cookie() -> dict[str, int]:
    raw = request.cookies.get("cart")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            cleaned = {}
            for k, v in data.items():
                try:
                    qty = int(v)
                    if qty > 0:
                        cleaned[str(int(k))] = qty
                except (ValueError, TypeError):
                    continue
            return cleaned
    except (json.JSONDecodeError, TypeError):
        pass
    return {}


def get_wishlist_from_cookie() -> list[int]:
    raw = request.cookies.get("wishlist")
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            seen = set()
            result = []
            for item in data:
                try:
                    pid = int(item)
                    if pid not in seen:
                        seen.add(pid)
                        result.append(pid)
                except (ValueError, TypeError):
                    continue
            return result
    except (json.JSONDecodeError, TypeError):
        pass
    return []


def _cart_total_count(cart: dict[str, int]) -> int:
    return sum(cart.values())


def _set_cart_cookie(response, cart: dict[str, int]):
    response.set_cookie(
        "cart",
        json.dumps(cart),
        max_age=CART_COOKIE_MAX_AGE,
        samesite="Lax",
        path="/",
    )
    return response


def _set_wishlist_cookie(response, wishlist: list[int]):
    response.set_cookie(
        "wishlist",
        json.dumps(wishlist),
        max_age=WISHLIST_COOKIE_MAX_AGE,
        samesite="Lax",
        path="/",
    )
    return response


@customer_bp.route("/")
def home():
    categories = Category.query.order_by(Category.id.asc()).all()
    products = Product.query.order_by(Product.id.desc()).limit(8).all()
    return render_template(
        "customer/index.html",
        categories=categories,
        products=products,
    )


@customer_bp.route("/product")
@customer_bp.route("/products")
def products():
    categories = Category.query.order_by(Category.name.asc()).all()
    query = Product.query

    category_id = request.args.get("category", type=int)
    q = (request.args.get("q") or "").strip()
    min_price = request.args.get("min_price", type=float)
    max_price = request.args.get("max_price", type=float)
    sort = request.args.get("sort", "latest").strip()

    if category_id:
        query = query.filter(Product.category_id == category_id)

    if q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(Product.title.ilike(pattern), Product.description.ilike(pattern))
        )

    if min_price is not None:
        query = query.filter(Product.price >= min_price)

    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    if sort == "price_asc":
        query = query.order_by(Product.price.asc())
    elif sort == "price_desc":
        query = query.order_by(Product.price.desc())
    elif sort == "title_asc":
        query = query.order_by(Product.title.asc())
    else:
        sort = "latest"
        query = query.order_by(Product.id.desc())

    filtered_products = query.all()
    selected_category = db.session.get(Category, category_id) if category_id else None

    return render_template(
        "customer/products.html",
        products=filtered_products,
        categories=categories,
        selected_category=selected_category,
        selected_category_id=category_id,
        q=q,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
    )


@customer_bp.route("/view_product/<int:item_id>")
def view_product(item_id):
    product = Product.query.get_or_404(item_id)

    all_images = []
    if product.thumbnail:
        all_images.append(product.thumbnail)
    for img in product.images:
        if img.image_url and img.image_url not in all_images:
            all_images.append(img.image_url)
    if not all_images:
        all_images.append("no-profile.png")

    related_products = (
        Product.query.filter(
            Product.category_id == product.category_id, Product.id != product.id
        )
        .order_by(Product.id.desc())
        .limit(4)
        .all()
    )
    if not related_products:
        related_products = (
            Product.query.filter(Product.id != product.id)
            .order_by(Product.id.desc())
            .limit(4)
            .all()
        )

    wishlist = get_wishlist_from_cookie()
    is_in_wishlist = product.id in wishlist

    return render_template(
        "customer/view_product.html",
        product=product,
        all_images=all_images,
        related_products=related_products,
        is_in_wishlist=is_in_wishlist,
    )


@customer_bp.route("/about")
def about():
    return render_template("customer/about.html")


@customer_bp.route("/contact")
def contact():
    return render_template("customer/contact.html")


# ---------------- WISHLIST ---------------- #


@customer_bp.route("/wishlist")
@customer_bp.route("/favorites")
def wishlist():
    wishlist_ids = get_wishlist_from_cookie()
    products_list = []
    if wishlist_ids:
        found = Product.query.filter(Product.id.in_(wishlist_ids)).all()
        product_map = {p.id: p for p in found}
        for pid in wishlist_ids:
            if pid in product_map:
                products_list.append(product_map[pid])
    return render_template("customer/wishlist.html", products=products_list)


@customer_bp.route("/wishlist/toggle/<int:item_id>", methods=["GET", "POST"])
@customer_bp.route("/favorites/toggle/<int:item_id>", methods=["GET", "POST"])
def toggle_wishlist(item_id):
    product = Product.query.get_or_404(item_id)
    wishlist_ids = get_wishlist_from_cookie()

    if product.id in wishlist_ids:
        wishlist_ids.remove(product.id)
        in_wishlist = False
        message = f"Removed '{product.title}' from your wishlist."
    else:
        wishlist_ids.append(product.id)
        in_wishlist = True
        message = f"Saved '{product.title}' to your wishlist."

    if _is_ajax():
        resp = make_response(
            jsonify(
                {
                    "success": True,
                    "in_wishlist": in_wishlist,
                    "wishlist_count": len(wishlist_ids),
                    "message": message,
                }
            )
        )
        return _set_wishlist_cookie(resp, wishlist_ids)

    flash(message, "success" if in_wishlist else "info")
    resp = make_response(redirect(request.referrer or url_for("customer.wishlist")))
    return _set_wishlist_cookie(resp, wishlist_ids)


@customer_bp.route("/wishlist/remove/<int:item_id>", methods=["GET", "POST"])
@customer_bp.route("/favorites/remove/<int:item_id>", methods=["GET", "POST"])
def remove_from_wishlist(item_id):
    wishlist_ids = get_wishlist_from_cookie()
    if item_id in wishlist_ids:
        wishlist_ids.remove(item_id)
        flash("Item removed from wishlist.", "info")
    resp = make_response(redirect(request.referrer or url_for("customer.wishlist")))
    return _set_wishlist_cookie(resp, wishlist_ids)


@customer_bp.route("/wishlist/clear", methods=["GET", "POST"])
@customer_bp.route("/favorites/clear", methods=["GET", "POST"])
def clear_wishlist():
    flash("Wishlist cleared.", "info")
    resp = make_response(redirect(url_for("customer.wishlist")))
    return _set_wishlist_cookie(resp, [])


# ---------------- SHOPPING CART ---------------- #


@customer_bp.route("/cart")
def cart():
    cart_data = get_cart_from_cookie()
    cart_items = []
    total_price = 0.0

    if cart_data:
        product_ids = [int(pid) for pid in cart_data.keys()]
        found_products = Product.query.filter(Product.id.in_(product_ids)).all()
        product_map = {p.id: p for p in found_products}

        for pid_str, qty in cart_data.items():
            pid = int(pid_str)
            product = product_map.get(pid)
            if not product:
                continue
            unit_price = float(product.price)
            item_total = round(unit_price * qty, 2)
            total_price += item_total
            cart_items.append(
                {
                    "product": product,
                    "quantity": qty,
                    "item_total": item_total,
                    "in_stock": product.stock >= qty,
                }
            )

    return render_template(
        "customer/cart.html",
        cart_items=cart_items,
        total_price=round(total_price, 2),
    )


@customer_bp.route("/add_to_cart/<int:item_id>", methods=["POST"])
def add_to_cart(item_id):
    product = Product.query.get_or_404(item_id)
    qty_raw = request.form.get("quantity")
    if qty_raw is None and request.is_json:
        qty_raw = (request.get_json(silent=True) or {}).get("quantity")
    try:
        quantity = max(1, int(qty_raw or 1))
    except (ValueError, TypeError):
        quantity = 1

    if product.stock <= 0:
        msg = f"'{product.title}' is currently out of stock."
        if _is_ajax():
            return jsonify(
                {
                    "success": False,
                    "message": msg,
                    "cart_count": _cart_total_count(get_cart_from_cookie()),
                }
            ), 400
        flash(msg, "warning")
        return redirect(request.referrer or url_for("customer.view_product", item_id=item_id))

    cart_data = get_cart_from_cookie()
    pid_key = str(product.id)
    new_qty = min(product.stock, cart_data.get(pid_key, 0) + quantity)
    cart_data[pid_key] = new_qty

    msg = f"Added '{product.title}' to your bag."
    if _is_ajax():
        resp = make_response(
            jsonify(
                {
                    "success": True,
                    "message": msg,
                    "cart_count": _cart_total_count(cart_data),
                }
            )
        )
        return _set_cart_cookie(resp, cart_data)

    flash(msg, "success")
    resp = make_response(redirect(request.referrer or url_for("customer.cart")))
    return _set_cart_cookie(resp, cart_data)


@customer_bp.route("/increase_cart/<int:item_id>", methods=["POST"])
def increase_cart(item_id):
    product = Product.query.get_or_404(item_id)
    cart_data = get_cart_from_cookie()
    pid_key = str(product.id)
    current_qty = cart_data.get(pid_key, 0)

    if current_qty < product.stock:
        cart_data[pid_key] = current_qty + 1
    else:
        flash(f"Only {product.stock} unit(s) of '{product.title}' available.", "warning")

    resp = make_response(redirect(url_for("customer.cart")))
    return _set_cart_cookie(resp, cart_data)


@customer_bp.route("/decrease_cart/<int:item_id>", methods=["POST"])
def decrease_cart(item_id):
    cart_data = get_cart_from_cookie()
    pid_key = str(item_id)
    if pid_key in cart_data:
        if cart_data[pid_key] > 1:
            cart_data[pid_key] -= 1
        else:
            del cart_data[pid_key]
    resp = make_response(redirect(url_for("customer.cart")))
    return _set_cart_cookie(resp, cart_data)


@customer_bp.route("/remove_from_cart/<int:item_id>", methods=["POST"])
def remove_from_cart(item_id):
    cart_data = get_cart_from_cookie()
    pid_key = str(item_id)
    if pid_key in cart_data:
        del cart_data[pid_key]
        flash("Item removed from bag.", "info")
    resp = make_response(redirect(url_for("customer.cart")))
    return _set_cart_cookie(resp, cart_data)


@customer_bp.route("/clear_cart", methods=["GET", "POST"])
def clear_cart():
    flash("Your shopping bag has been cleared.", "info")
    resp = make_response(redirect(url_for("customer.cart")))
    return _set_cart_cookie(resp, {})


# ---------------- CHECKOUT & ORDER ---------------- #


def _parse_selected_ids(cart_data: dict[str, int]) -> list[int]:
    if request.method == "POST":
        raw_list = request.form.getlist("selected_items")
        if not raw_list:
            raw_str = request.form.get("selected_items_str") or ""
            raw_list = [x.strip() for x in raw_str.split(",") if x.strip()]
    else:
        raw_str = request.args.get("selected") or ""
        raw_list = [x.strip() for x in raw_str.split(",") if x.strip()]

    selected_ids = []
    for val in raw_list:
        try:
            pid = int(val)
            if str(pid) in cart_data and pid not in selected_ids:
                selected_ids.append(pid)
        except (ValueError, TypeError):
            continue

    if not selected_ids:
        selected_ids = [int(k) for k in cart_data.keys()]
    return selected_ids


@customer_bp.route("/checkout", methods=["GET", "POST"])
def checkout():
    cart_data = get_cart_from_cookie()
    if not cart_data:
        flash("Your bag is empty.", "warning")
        return redirect(url_for("customer.cart"))

    selected_ids = _parse_selected_ids(cart_data)
    products_found = Product.query.filter(Product.id.in_(selected_ids)).all()
    product_map = {p.id: p for p in products_found}

    checkout_items = []
    total_price = 0.0
    for pid in selected_ids:
        product = product_map.get(pid)
        if not product:
            continue
        qty = cart_data.get(str(pid), 0)
        if qty <= 0:
            continue
        item_total = round(float(product.price) * qty, 2)
        total_price += item_total
        checkout_items.append(
            {
                "product": product,
                "quantity": qty,
                "item_total": item_total,
            }
        )

    if not checkout_items:
        flash("No valid items selected for checkout.", "warning")
        return redirect(url_for("customer.cart"))

    total_price = round(total_price, 2)
    prefill = {
        "buyer_name": current_user.username if current_user else "",
        "buyer_phone": (current_user.phone_number or "") if current_user else "",
        "buyer_email": current_user.email if current_user else "",
    }
    selected_items_str = ",".join(str(item["product"].id) for item in checkout_items)

    return render_template(
        "customer/checkout.html",
        checkout_items=checkout_items,
        total_price=total_price,
        prefill=prefill,
        selected_items_str=selected_items_str,
    )


def _send_telegram_order_notification(
    buyer_name: str,
    buyer_phone: str,
    buyer_email: str,
    buyer_address: str,
    order_notes: str,
    order_items: list[dict],
    total_price: float,
) -> None:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    chat_id = os.getenv("CHAT_ID", "").strip()
    if (
        not bot_token
        or not chat_id
        or bot_token == "your_telegram_bot_token_here"
        or chat_id == "your_telegram_chat_id_here"
    ):
        return

    lines = [
        "<b>New Order Received — KROMA Store</b>",
        "",
        f"<b>Customer:</b> {html.escape(buyer_name)}",
        f"<b>Phone:</b> {html.escape(buyer_phone)}",
        f"<b>Email:</b> {html.escape(buyer_email or 'N/A')}",
        f"<b>Address:</b> {html.escape(buyer_address)}",
    ]
    if order_notes:
        lines.append(f"<b>Notes:</b> {html.escape(order_notes)}")

    lines.append("")
    lines.append("<b>Items:</b>")
    for item in order_items:
        title = html.escape(item["product"].title)
        qty = item["quantity"]
        subtotal = item["item_total"]
        lines.append(f"• {title} × {qty} — ${subtotal:.2f}")

    lines.append("")
    lines.append(f"<b>Total Paid (KHQR):</b> ${total_price:.2f}")

    try:
        requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": "\n".join(lines),
                "parse_mode": "HTML",
            },
            timeout=5,
        )
    except requests.RequestException:
        pass


@customer_bp.route("/place_order", methods=["POST"])
def place_order():
    cart_data = get_cart_from_cookie()
    if not cart_data:
        flash("Your bag is empty.", "warning")
        return redirect(url_for("customer.cart"))

    buyer_name = (request.form.get("buyer_name") or "").strip()
    buyer_phone = (request.form.get("buyer_phone") or "").strip()
    buyer_email = (request.form.get("buyer_email") or "").strip()
    buyer_address = (request.form.get("buyer_address") or "").strip()
    order_notes = (request.form.get("order_notes") or "").strip()

    if not buyer_name or not buyer_phone or not buyer_address:
        flash("Please complete your name, phone number, and delivery address.", "danger")
        return redirect(url_for("customer.checkout"))

    selected_ids = _parse_selected_ids(cart_data)
    products_found = Product.query.filter(Product.id.in_(selected_ids)).all()
    product_map = {p.id: p for p in products_found}

    order_items = []
    total_price = 0.0
    for pid in selected_ids:
        product = product_map.get(pid)
        qty = cart_data.get(str(pid), 0)
        if not product or qty <= 0:
            continue
        product.stock = max(0, product.stock - qty)
        item_total = round(float(product.price) * qty, 2)
        total_price += item_total
        order_items.append(
            {
                "product": product,
                "quantity": qty,
                "item_total": item_total,
            }
        )
        cart_data.pop(str(pid), None)

    if not order_items:
        flash("No valid items found to place order.", "warning")
        return redirect(url_for("customer.cart"))

    db.session.commit()
    total_price = round(total_price, 2)

    _send_telegram_order_notification(
        buyer_name=buyer_name,
        buyer_phone=buyer_phone,
        buyer_email=buyer_email,
        buyer_address=buyer_address,
        order_notes=order_notes,
        order_items=order_items,
        total_price=total_price,
    )

    flash(
        f"Order confirmed! Thank you, {buyer_name}. Total: ${total_price:.2f}.",
        "success",
    )
    resp = make_response(redirect(url_for("customer.home")))
    return _set_cart_cookie(resp, cart_data)
