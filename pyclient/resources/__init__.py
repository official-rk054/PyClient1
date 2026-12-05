"""Resource interfaces for PyClient."""

from pyclient.resources.auth import AuthResource
from pyclient.resources.categories import CategoriesResource
from pyclient.resources.orders import OrdersResource
from pyclient.resources.products import ProductsResource
from pyclient.resources.specifications import SpecificationsResource

__all__ = [
    "AuthResource",
    "CategoriesResource",
    "OrdersResource",
    "ProductsResource",
    "SpecificationsResource",
]
