import asyncio
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass

import pytest
from fastapi import Depends, Request

from fastapi_depends import DepContainer, inject


@dataclass
class _DummyApp:
    app_value: str


async def test_inject_async_and_sync_dependencies() -> None:
    def sync_dep() -> str:
        return "sync"

    async def async_dep() -> str:
        return "async"

    @inject
    async def handler(
        pos_value: str,
        regular_value: str,
        sync_val: str = Depends(sync_dep),
        async_val: str = Depends(async_dep),
    ) -> tuple[str, str, str, str]:
        """Sample handler docstring."""
        return (pos_value, regular_value, sync_val, async_val)

    assert handler.__name__ == "handler"
    assert handler.__doc__ == "Sample handler docstring."
    assert await handler("pos", regular_value="kw") == ("pos", "kw", "sync", "async")


async def test_inject_generator_dependencies_teardown() -> None:
    events: list[str] = []

    def sync_gen() -> Iterator[str]:
        events.append("sync_enter")
        try:
            yield "sync_res"
        finally:
            events.append("sync_exit")

    async def async_gen() -> AsyncIterator[str]:
        events.append("async_enter")
        try:
            yield "async_res"
        finally:
            events.append("async_exit")

    @inject
    async def handler(
        sync_res: str = Depends(sync_gen),
        async_res: str = Depends(async_gen),
    ) -> tuple[str, str]:
        events.append("body")
        return (sync_res, async_res)

    result = await handler()
    assert result == ("sync_res", "async_res")
    assert events == ["sync_enter", "async_enter", "body", "async_exit", "sync_exit"]


async def test_inject_generator_teardown_on_error() -> None:
    cleaned_up: list[bool] = []

    async def async_gen() -> AsyncIterator[str]:
        try:
            yield "resource"
        finally:
            cleaned_up.append(True)

    @inject
    async def failing_handler(resource: str = Depends(async_gen)) -> str:
        raise RuntimeError(resource)

    with pytest.raises(RuntimeError, match="resource"):
        await failing_handler()

    assert cleaned_up == [True]


async def test_diamond_dependency_caching() -> None:
    calls = [0]

    async def shared_dep() -> int:
        calls[0] += 1
        return calls[0]

    async def left_dep(shared: int = Depends(shared_dep)) -> int:
        return shared

    async def right_dep(shared: int = Depends(shared_dep)) -> int:
        return shared

    @inject
    async def cached_handler(
        left: int = Depends(left_dep),
        right: int = Depends(right_dep),
    ) -> tuple[int, int]:
        return (left, right)

    assert await cached_handler() == (1, 1)
    assert calls[0] == 1

    async def uncached_left(shared: int = Depends(shared_dep, use_cache=False)) -> int:
        return shared

    async def uncached_right(shared: int = Depends(shared_dep, use_cache=False)) -> int:
        return shared

    @inject
    async def uncached_handler(
        left: int = Depends(uncached_left),
        right: int = Depends(uncached_right),
    ) -> tuple[int, int]:
        return (left, right)

    assert await uncached_handler() == (2, 3)
    assert calls[0] == 3


async def test_dep_container_inject_and_register() -> None:
    container = DepContainer()
    container.setup_app(_DummyApp(app_value="hello"))

    async def app_dep(request: Request) -> str:
        return str(request.app.app_value)

    @container.inject
    async def direct(val: str, dep_val: str = Depends(app_dep)) -> tuple[str, str]:
        return (val, dep_val)

    @container.register("my_key")
    async def registered(val: str, dep_val: str = Depends(app_dep)) -> tuple[str, str]:
        return (val, dep_val)

    assert await direct("a") == ("a", "hello")
    assert await registered("b") == ("b", "hello")
    assert await container.callback_map["my_key"]("c") == ("c", "hello")


async def test_dep_container_concurrent_exit_stacks() -> None:
    container = DepContainer()
    container.setup_app(_DummyApp(app_value="concurrent"))
    active_resources: set[int] = set()
    counter = [0]

    async def resource_dep() -> AsyncIterator[int]:
        counter[0] += 1
        resource_id = counter[0]
        active_resources.add(resource_id)
        try:
            yield resource_id
        finally:
            active_resources.remove(resource_id)

    @container.inject
    async def task(delay: float, resource_id: int = Depends(resource_dep)) -> bool:
        await asyncio.sleep(delay)
        return resource_id in active_resources

    first_ok, second_ok = await asyncio.gather(task(0.05), task(0.01))
    assert first_ok is True
    assert second_ok is True
    assert not active_resources
