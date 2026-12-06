import json
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from app.tools.client import TOOLS

server = FastMCP(
    "InsightAgent",
    host="0.0.0.0",
    port=8001,
    stateless_http=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True, allowed_hosts=["mcp:8001", "localhost:8001", "127.0.0.1:8001"]
    ),
)


@server.tool()
async def search_documents(query: str, top_k: int = 5, filters: dict | None = None) -> str:
    return json.dumps(await TOOLS["search_documents"](query, top_k, filters))


@server.tool()
async def describe_schema(table: str | None = None) -> str:
    return json.dumps(await TOOLS["describe_schema"](table))


@server.tool()
async def run_sql(sql: str, run_id: str | None = None) -> str:
    return json.dumps(await TOOLS["run_sql"](sql, run_id))


if __name__ == "__main__":
    server.run(transport="streamable-http")
