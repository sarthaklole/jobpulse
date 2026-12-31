"""MCP client for Youth4work's public read-only server (Streamable HTTP)."""
import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "https://mcp.youth4work.com/public/mcp"
DELAY = 1.05  # seconds between calls; the published limit is 60 a minute


class ProviderError(Exception):
    pass


def payload(result):
    if result.isError:
        raise ProviderError(f"tool error: {result.content}")
    if result.structuredContent:
        return result.structuredContent
    try:
        return json.loads(result.content[0].text)
    except (IndexError, AttributeError, ValueError):
        raise ProviderError("response was not JSON")


def listing(data):
    """Return the job list; fail loudly if the response shape is not recognised."""
    if isinstance(data, list):
        return data
    for key in ("jobs", "results", "items", "data"):
        if isinstance(data.get(key), list):
            return data[key]
    raise ProviderError(f"unknown response shape, keys: {list(data)}")


async def _collect(queries, max_pages, skip_ids=None):
    skip_ids = set(skip_ids or ())
    async with streamablehttp_client(URL, timeout=30) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            async def call(name, args):
                await asyncio.sleep(DELAY)
                return payload(await asyncio.wait_for(session.call_tool(name, args), 30))

            jobs = {}
            seen = set(skip_ids)
            for query, city in queries:
                for page in range(1, max_pages + 1):
                    args = {"page": page}
                    if query:
                        args["query"] = query
                    if city:
                        args["city"] = city
                    data = await call("search_jobs", args)
                    items = listing(data)
                    if not items:
                        break
                    for item in items:
                        key = str(item.get("id") or item.get("job_id") or item.get("jobId") or "")
                        if key and key not in seen:
                            seen.add(key)
                            detail = await call("get_job", {"job_id": int(key)})
                            jobs[key] = {**item, **detail.get("job", detail), "id": key}
                        elif not key:
                            jobs[f"noid{len(jobs)}"] = item
                    if not (isinstance(data, dict) and data.get("hasMore")):
                        break
            return list(jobs.values())


def fetch_jobs(queries, max_pages=1, attempts=3, skip_ids=None):
    for attempt in range(1, attempts + 1):
        try:
            return asyncio.run(_collect(queries, max_pages, skip_ids=skip_ids))
        except ProviderError:
            raise
        except Exception as error:  # network, timeout, protocol
            if attempt == attempts or "429" in repr(error):
                raise ProviderError(repr(error))
            asyncio.run(asyncio.sleep(5 * attempt))
