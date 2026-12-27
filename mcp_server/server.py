
import json
import os
from urllib.parse import urlencode
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from pydantic import AnyHttpUrl
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token

API_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
MCP_PUBLIC_URL = os.getenv(
    "MCP_PUBLIC_URL",
    "http://127.0.0.1:8001/mcp"
)


class TwiggyTokenVerifier(TokenVerifier):

    async def verify_token(self, token: str) -> AccessToken | None:
        req = Request(
            f"{API_URL}/api/auth/verify",
            headers={"Authorization": f"Bearer {token}"}
        )

        try:
            with urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            return AccessToken(
                token=token,
                client_id=data["user_id"],
                scopes=["user"]
            )
        except Exception:
            return None


def get_authenticated_user_id():
    token = get_access_token()

    if token is None:
        raise ValueError("Authentication required")

    return token.client_id


mcp = MCPServer(
    "Twiggy Genie",
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(API_URL),
        resource_server_url=AnyHttpUrl(MCP_PUBLIC_URL),
        required_scopes=["user"],
        validate_token_resource=False
    )
)


@mcp.tool()
def greet(name: str) -> str:
    """Greet a user to test the MCP server."""
    return f"Hello {name}! Welcome to Twiggy Genie."


@mcp.tool()
def search_restaurants(city: str = "", cuisine: str = "", open_only: bool = False) -> dict:
    """Search restaurants by city, cuisine, and availability."""
    params = {}

    if city:
        params["city"] = city
    if cuisine:
        params["cuisine"] = cuisine
    if open_only:
        params["open_only"] = "true"

    url = f"{API_URL}/restaurants"
    if params:
        url += "?" + urlencode(params)

    with urlopen(url, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get all menu dishes for a restaurant."""
    url = f"{API_URL}/restaurants/{restaurant_id}/menu"

    with urlopen(url, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart."""
    user_id = get_authenticated_user_id()

    data = {"dish_id": dish_id, "quantity": quantity}
    req = Request(
        f"{API_URL}/cart/{user_id}/items",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))

    except HTTPError as error:
        body = error.read().decode("utf-8")
        try:
            detail = json.loads(body)
        except json.JSONDecodeError:
            detail = body

        return {
            "success": False,
            "status_code": error.code,
            "error": detail
        }

@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's cart."""
    user_id = get_authenticated_user_id()

    with urlopen(f"{API_URL}/cart/{user_id}", timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


@mcp.tool()
def preview_order() -> dict:
    """Preview the authenticated user's cart."""
    user_id = get_authenticated_user_id()
    req = Request(f"{API_URL}/orders/{user_id}/preview", method="POST")

    with urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


@mcp.tool()
def place_order(
    confirmation_id: str,
    extra_confirmation: bool = False
) -> dict:
    """Place an order using the authenticated user's confirmation ID."""
    user_id = get_authenticated_user_id()

    params = urlencode({
    "confirmation_id": confirmation_id,
    "extra_confirmation": str(extra_confirmation).lower()
    })
    req = Request(
        f"{API_URL}/orders/{user_id}/place?{params}",
        method="POST"
    )

    with urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


@mcp.tool()
def track_order(order_id: str) -> dict:
    """Track an order belonging to the authenticated user."""
    user_id = get_authenticated_user_id()
    params = urlencode({"user_id": user_id})

    url = f"{API_URL}/orders/{order_id}?{params}"

    with urlopen(url, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """Cancel an order belonging to the authenticated user."""
    user_id = get_authenticated_user_id()
    params = urlencode({"user_id": user_id})

    req = Request(
        f"{API_URL}/orders/{order_id}/cancel?{params}",
        method="POST"
    )

    with urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


if __name__ == "__main__":
   mcp.run(
    transport="streamable-http",
    host="0.0.0.0",
    port=int(os.getenv("PORT", "8001"))
)
   