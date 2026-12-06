from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from app.config import settings
from app.retrieval.pipeline import search_documents
from app.tools.sql_tool import run_sql, describe_schema
import json

TOOLS = {"search_documents": search_documents, "run_sql": run_sql, "describe_schema": describe_schema}


async def call(name: str, **kwargs):
    if not settings().use_mcp:
        return await TOOLS[name](**kwargs)
    async with streamablehttp_client(settings().mcp_url) as (read, write, _):
        async with ClientSession(read, write) as client:
            await client.initialize()
            result = await client.call_tool(name, kwargs)
            if result.isError:
                raise ValueError(result.content[0].text)
            return json.loads(result.content[0].text)
