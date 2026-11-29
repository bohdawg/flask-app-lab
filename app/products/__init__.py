from flask import Blueprint

product_bp = Blueprint(
    "products",
    __name__,
    url_prefix="/product",
    template_folder="templates/products",
    static_folder="static"
)

from . import views, models