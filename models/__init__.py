from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from models.user import User
from models.category import Category
from models.product import Product
from models.productImage import ProductImage

__all__ = ["db", "User", "Category", "Product", "ProductImage"]
