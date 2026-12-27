
import asyncio
import json
import httpx2
from mcp import Client


class BearerAuth(httpx2.Auth):
    def __init__(self, token):
        self.token = token

    def auth_flow(self, request):
        request.headers["Authorization"] = f"Bearer {self.token}"
        yield request


def get_data(result):
    """Extract the returned data from an MCP tool result."""
    if getattr(result, "isError", False):
        raise RuntimeError(f"Tool error: {result}")

    structured = getattr(result, "structuredContent", None)
    if structured:
        return structured

    for item in getattr(result, "content", []):
        if getattr(item, "text", None):
            try:
                return json.loads(item.text)
            except json.JSONDecodeError:
                return item.text

    return result


async def main():
    token = input("Paste your access token here: ").strip()

    async with Client(
        "http://127.0.0.1:8001/mcp",
        auth=BearerAuth(token)
    ) as client:

        # 1. Check authentication
        tools = await client.list_tools()
        print("\n1. AUTHENTICATION SUCCESSFUL")
        print("Available tools:", [t.name for t in tools.tools])

        # 2. Search restaurants
        result = await client.call_tool(
            "search_restaurants",
            {"city": "Hyderabad", "open_only": True}
        )
        restaurants_data = get_data(result)
        print("\n2. RESTAURANT SEARCH:")
        print(restaurants_data)

        restaurant_list = restaurants_data["restaurants"]
        if not restaurant_list:
            print("No open restaurants found.")
            return

        restaurant_id = restaurant_list[0]["id"]

        # 3. Get menu
        result = await client.call_tool(
            "get_menu",
            {"restaurant_id": restaurant_id}
        )
        menu_data = get_data(result)
        print("\n3. MENU:")
        print(menu_data)

        menu = menu_data["menu"]
        if not menu:
            print("No dishes found.")
            return

        dish_id = menu[0]["id"]

        # 4. Add dish to cart
        result = await client.call_tool(
            "add_to_cart",
            {"dish_id": dish_id, "quantity": 1}
        )
        print("\n4. ADD TO CART:")
        print(get_data(result))

        # 5. View cart
        result = await client.call_tool("view_cart", {})
        print("\n5. VIEW CART:")
        print(get_data(result))

        # 6. Preview order
        result = await client.call_tool("preview_order", {})
        preview = get_data(result)
        print("\n6. ORDER PREVIEW:")
        print(preview)

        confirmation_id = preview["confirmation_id"]

        # 7. Place order
        result = await client.call_tool(
            "place_order",
            {"confirmation_id": confirmation_id}
        )
        order_data = get_data(result)
        print("\n7. PLACE ORDER:")
        print(order_data)

        order_id = order_data["order"]["order_id"]

        # 8. Track order
        result = await client.call_tool(
            "track_order",
            {"order_id": order_id}
        )
        print("\n8. TRACK ORDER:")
        print(get_data(result))

        # 9. Cancel order
        result = await client.call_tool(
            "cancel_order",
            {"order_id": order_id}
        )
        print("\n9. CANCEL ORDER:")
        print(get_data(result))

        print("\nCOMPLETE ORDERING FLOW TEST FINISHED!")


if __name__ == "__main__":
    asyncio.run(main())
