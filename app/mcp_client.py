
"""Synchronous bridge to the project's MCP stdio servers."""

import asyncio
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def _exception_messages(exc: BaseException) -> list[str]:
    nested = getattr(exc, "exceptions", None)

    if nested:
        messages = []
        for child in nested:
            messages.extend(_exception_messages(child))
        return messages

    return [f"{type(exc).__name__}: {exc}"]


async def _invoke(module: str, tool_name: str, args: dict) -> list[str]:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-u", "-m", module],
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )

    try:
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await asyncio.wait_for(session.initialize(), timeout=30)

                result = await asyncio.wait_for(
                    session.call_tool(tool_name, args),
                    timeout=240,
                )

                messages = [
                    item.text
                    for item in (result.content or [])
                    if getattr(item, "text", None) is not None
                ]

                if result.isError:
                    details = "; ".join(messages) or "No error details returned."
                    raise RuntimeError(
                        f"MCP tool {tool_name!r} failed: {details[:1500]}"
                    )

                return messages

    except Exception as exc:
        details = " | ".join(_exception_messages(exc))
        raise RuntimeError(
            f"MCP call {module}.{tool_name} failed: {details[:2000]}"
        ) from None


def _run_in_thread(module: str, tool_name: str, args: dict) -> list[str]:
    return asyncio.run(_invoke(module, tool_name, args))


def call_mcp_tool(module: str, tool_name: str, args: dict) -> list[str]:
    """Call MCP tools safely from synchronous or asynchronous contexts."""

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return _run_in_thread(module, tool_name, args)

    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(
            _run_in_thread,
            module,
            tool_name,
            args,
        ).result()
