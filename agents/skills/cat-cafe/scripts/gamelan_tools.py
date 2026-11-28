"""Native Gamelan ToolSource adapter; no coordinator or replay engine."""
import asyncio

from cat_cafe import LOCAL, OPERATIONS, ContractError, canonical, describe, execute


def build_tools(client, *, operations=None, authorize=None):
    """Bind scope at the host. Effects require a host decision on every invocation.

    authorize(operation, scope, args) -> bool must be a synchronous, trusted
    policy decision. Its presence alone does not grant authority.
    """
    from gamelan import ToolSource

    source = ToolSource()
    names = ([n for n, op in OPERATIONS.items() if op.effect == "read"] + list(LOCAL)
             if operations is None else list(operations))
    if len(set(names)) != len(names):
        raise ContractError("duplicate Gamelan operation")
    for name in names:
        spec = describe(name)
        if spec["effect"] not in {"read", "local"} and authorize is None:
            raise ContractError("effectful tool requires host authorization callback")

        async def handler(args, operation=name):
            # Gamelan owns the task lifecycle and correlation. A cancellation
            # does not necessarily cancel a request already dispatched in a thread.
            result = await asyncio.to_thread(execute, operation, args, client, authorize)
            return canonical(result)

        source.register_raw("cat_cafe_" + name.replace(".", "_"),
                            name + " (" + spec["effect"] + "); inspect result status and coverage",
                            spec["arguments"], handler)
    return source
