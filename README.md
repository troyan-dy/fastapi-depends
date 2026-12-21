# fastapi-depends

[![CI](https://github.com/troyan-dy/fastapi-depends/actions/workflows/ci.yml/badge.svg)](https://github.com/troyan-dy/fastapi-depends/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/fastapi-depends.svg)](https://pypi.org/project/fastapi-depends/)
[![Python versions](https://img.shields.io/pypi/pyversions/fastapi-depends.svg)](https://pypi.org/project/fastapi-depends/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Use your FastAPI dependencies outside of FastAPI applications (workers, CLI scripts, message consumers, scheduled tasks, etc.).

- Supports **Python 3.11+** and **FastAPI 0.162+**
- Works with `async`, sync, generator, and async generator (`yield`) dependencies
- Supports nested dependencies, per-call dependency caching (`use_cache`), and `Request.app` access via `DepContainer`
- Ships with `py.typed` type annotations

## Install

```bash
pip install fastapi-depends
```

With Poetry:

```bash
poetry add fastapi-depends
```

With uv:

```bash
uv add fastapi-depends
```

## Usage

### Simple

Call FastAPI dependencies directly without binding to a `fastapi.Request` object:

```python
import asyncio

from fastapi import Depends

from fastapi_depends import inject


async def str_dep() -> str:
    return "str_dep"


@inject
async def main(pos_value: str, regular_value: str, str_dep: str = Depends(str_dep)):
    return (pos_value, regular_value, str_dep)


if __name__ == "__main__":
    result = asyncio.run(main("pos_value", regular_value="regular_value"))
    print(f"{result=}")
```

### With your application

Provide a `fastapi.Request`-compatible object with an `app` attribute using `DepContainer`:

```python
import asyncio

from fastapi import Depends, Request

from fastapi_depends import DepContainer

container = DepContainer()


async def str_dep(request: Request) -> str:
    return request.app.app_value


@container.inject
async def main(pos_value: str, regular_value: str, str_dep: str = Depends(str_dep)):
    return (pos_value, regular_value, str_dep)


class MyApp:
    def __init__(self, app_value: str) -> None:
        self.app_value = app_value


app = MyApp(app_value="app_value")
container.setup_app(app)

if __name__ == "__main__":
    result = asyncio.run(main("pos_value", regular_value="regular_value"))
    print(f"{result=}")
```

### Register a callback by key

Similar to `@container.inject`, while also storing the wrapped callback in `DepContainer.callback_map`:

```python
import asyncio

from fastapi import Depends, Request

from fastapi_depends import DepContainer


async def str_dep(request: Request) -> str:
    return request.app.app_value


container = DepContainer()


@container.register("my_key")
async def main(pos_value: str, regular_value: str, str_dep: str = Depends(str_dep)):
    return (pos_value, regular_value, str_dep)


class MyApp:
    def __init__(self, app_value: str) -> None:
        self.app_value = app_value


app = MyApp(app_value="app_value")
container.setup_app(app)

if __name__ == "__main__":
    result = asyncio.run(container.callback_map["my_key"]("pos_value", regular_value="regular_value"))
    print(f"{result=}")
```

## Development

```bash
poetry install
poetry run black --check .
poetry run isort --check-only .
poetry run flake8
poetry run mypy fastapi_depends
poetry run pytest
poetry run python -m examples
```
