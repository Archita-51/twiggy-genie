

import asyncio
import httpx2
from mcp import Client

class BearerAuth(httpx2.Auth):
    def __init__(self, token):
        self.token = token

    def auth_flow(self, request):
        request.headers["Authorization"] = f"Bearer {self.token}"
        yield request

async def main():
    token = input("Enter your fresh access token: ").strip()

    async with Client(
        "http://127.0.0.1:8001/mcp",
        auth=BearerAuth(token)
    ) as client:
        result = await client.list_tools()

        print("\nMCP TOOL INPUT SCHEMAS")

        for tool in result.tools:
            print(f"\nTool: {tool.name}")
            print(tool.input_schema)

if __name__ == "__main__":
    asyncio.run(main())
