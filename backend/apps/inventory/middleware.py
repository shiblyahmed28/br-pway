from collections.abc import Callable
from typing import Any

from django.http import HttpRequest, HttpResponse

from .services.door import route_var


class StockDoorMiddleware:
    """Tells the stock services by which route a request came (`services/door.py`)."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        token = route_var.set("")  # no route known yet: closed
        try:
            return self.get_response(request)
        finally:
            route_var.reset(token)

    def process_view(self, request: HttpRequest, view: Any, args: Any, kwargs: Any) -> None:
        match = request.resolver_match
        route_var.set(str(match.route) if match is not None else "")
