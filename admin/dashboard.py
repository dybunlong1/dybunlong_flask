from flask import Blueprint, render_template
from auth_decorators import login_required, staff_required
from models import Product, Category, User

dashboard_bp = Blueprint("admin_dashboard", __name__, url_prefix="/admin")


@dashboard_bp.route("")
@dashboard_bp.route("/")
@dashboard_bp.route("/dashboard")
@login_required
@staff_required
def admin_dashboard():
    stats = {
        "total_products": Product.query.count(),
        "total_categories": Category.query.count(),
        "total_users": User.query.count(),
    }
    recent_products = Product.query.order_by(Product.id.desc()).limit(5).all()
    low_stock_products = (
        Product.query.filter(Product.stock <= 5).order_by(Product.stock.asc()).limit(5).all()
    )
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_products=recent_products,
        low_stock_products=low_stock_products,
    )
