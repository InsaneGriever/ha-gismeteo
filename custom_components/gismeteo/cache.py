#  Copyright (c) 2018, Vladimir Maksimenko <vl.maksime@gmail.com>
#  Copyright (c) 2019-2022, Andrey "Limych" Khrolenok <andrey@khrolenok.ru>
#
# Version 3.1.0
"""Cache controller."""

import logging
import os
import time
from asyncio import to_thread
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

_LOGGER = logging.getLogger(__name__)


class Cache:
    """Data caching class."""

    def __init__(self, params: dict[str, Any] | None = None) -> None:
        """Initialize cache."""
        _LOGGER.debug("Initializing cache")
        params = params or {}

        cache_dir = params.get("cache_dir")
        #
        self._cache_time = params.get("cache_time", 0)
        self._domain = params.get("domain")

        self._cache_dir = Path(os.path.abspath(cache_dir)) if cache_dir else None

        if self._cache_dir and params.get("clean_dir", False):
            self._clean_dir()

    def _clean_dir(self, cache_time: int = 0) -> None:
        """Clean cache."""
        now_time = time.time()
        cache_time = max(cache_time, self._cache_time)

        if self._cache_dir and self._cache_dir.exists():
            _LOGGER.debug("Cleaning cache directory %s", self._cache_dir)
            files = os.listdir(self._cache_dir)
            _LOGGER.debug(files)
            for file_name in files:
                if self._domain and not file_name.startswith(f"{self._domain}."):
                    continue
                file_path = self._cache_dir / file_name
                try:
                    file_time = file_path.stat().st_mtime
                    if file_path.is_file() and (file_time + cache_time) <= now_time:
                        file_path.unlink()
                except FileNotFoundError:  # pragma: no cover
                    pass

    def _get_file_path(self, file_name: str) -> Path:
        """Get path of cache file."""
        if self._cache_dir is None:
            raise ValueError("No cache directory configured")
        if self._domain:
            file_name = f"{self._domain}.{file_name}"
        return self._cache_dir / file_name

    def cached_for(self, file_name: str) -> float | None:
        """Return caching time of file if exists. Otherwise, None."""
        file_path = self._get_file_path(file_name)
        if not file_path.exists() or not file_path.is_file():
            return None

        file_time = file_path.stat().st_mtime
        return time.time() - file_time

    def is_cached(self, file_name: str, cache_time: int = 0) -> bool:
        """Return True if cache file is exists."""
        file_path = self._get_file_path(file_name)
        if not file_path.exists() or not file_path.is_file():
            return False

        file_time = file_path.stat().st_mtime
        cache_time = max(cache_time, self._cache_time)
        return (file_time + cache_time) > time.time()

    async def async_read_cache(self, file_name: str, cache_time: int = 0) -> str | None:
        """Read a fresh cached response without blocking the event loop."""
        if self._cache_dir is None:
            return None
        return await to_thread(self._read_cache, file_name, cache_time)

    def _read_cache(self, file_name: str, cache_time: int) -> str | None:
        try:
            if self.is_cached(file_name, cache_time):
                return self._get_file_path(file_name).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            _LOGGER.debug("Could not read Gismeteo cache", exc_info=True)
        return None

    async def async_save_cache(self, file_name: str, content: str) -> None:
        """Write a response without exposing partially written files."""
        if self._cache_dir is not None:
            await to_thread(self._save_cache, file_name, content)

    def _save_cache(self, file_name: str, content: str) -> None:
        file_path = self._get_file_path(file_name)
        temporary_path = None
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=file_path.parent, delete=False
            ) as fp:
                temporary_path = Path(fp.name)
                fp.write(content)
            temporary_path.replace(file_path)
        except OSError:
            _LOGGER.debug("Could not save Gismeteo cache", exc_info=True)
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    _LOGGER.debug("Could not clean up Gismeteo cache", exc_info=True)
