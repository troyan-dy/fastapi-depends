from functools import wraps
from typing import Any, Callable

from fastapi_depends.core import FuncType, get_values
from fastapi_depends.fake_request import FakeRequest


class DepContainer:
    def __init__(self) -> None:
        self._key_func_map: dict[str, FuncType] = {}

    @property
    def callback_map(self) -> dict[str, FuncType]:
        return self._key_func_map

    def setup_app(self, app: Any) -> None:
        self.request = FakeRequest(app=app)

    def inject(self, func: FuncType) -> FuncType:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            request = FakeRequest(app=self.request.app)
            dep_values = await get_values(func, request=request)
            kwargs = {**kwargs, **dep_values}
            try:
                return await func(*args, **kwargs)
            finally:
                await request.scope["func_stack"].__aexit__(None, None, None)

        return wrapper

    def register(self, key: str) -> Callable[[FuncType], FuncType]:
        def decorator(func: FuncType) -> FuncType:
            wrapper = self.inject(func)
            self._key_func_map[key] = wrapper
            return wrapper

        return decorator
