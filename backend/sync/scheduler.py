"""backend/sync/scheduler.py — 后台自动同步调度器"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Optional

from sync.service import execute_sync, needs_initial_sync


class SyncScheduler:
    def __init__(
        self,
        *,
        enabled: bool,
        startup_sync: bool,
        schedule_hour: int,
        schedule_minute: int,
        retry_count: int,
        retry_delay_seconds: int,
    ) -> None:
        self.enabled = enabled
        self.startup_sync = startup_sync
        self.schedule_hour = schedule_hour
        self.schedule_minute = schedule_minute
        self.retry_count = retry_count
        self.retry_delay_seconds = retry_delay_seconds
        self._lock = asyncio.Lock()
        self._task: Optional[asyncio.Task] = None
        self._startup_task: Optional[asyncio.Task] = None
        self._next_run_at: Optional[datetime] = None

    @property
    def next_run_at(self) -> Optional[datetime]:
        return self._next_run_at

    async def start(self) -> None:
        if not self.enabled:
            return

        force_startup_sync = needs_initial_sync()
        if self.startup_sync or force_startup_sync:
            self._startup_task = asyncio.create_task(
                self.run_once(trigger_source="startup", force=force_startup_sync)
            )

        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._startup_task is not None:
            self._startup_task.cancel()
            try:
                await self._startup_task
            except asyncio.CancelledError:
                pass
            self._startup_task = None

        if self._task is None:
            return

        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None

    async def trigger_manual(self, force: bool = True) -> dict[str, object]:
        return await self.run_once(trigger_source="manual", force=force)

    async def run_once(self, trigger_source: str, force: bool = False) -> dict[str, object]:
        async with self._lock:
            last_error: Exception | None = None
            for attempt in range(self.retry_count + 1):
                try:
                    return await asyncio.to_thread(execute_sync, trigger_source, force)
                except Exception as error:
                    last_error = error
                    if attempt >= self.retry_count:
                        raise
                    await asyncio.sleep(self.retry_delay_seconds)
            raise last_error or RuntimeError("同步失败")

    async def _loop(self) -> None:
        while True:
            next_run_at = self._compute_next_run_at()
            self._next_run_at = next_run_at
            sleep_seconds = max((next_run_at - datetime.now()).total_seconds(), 1)
            await asyncio.sleep(sleep_seconds)
            try:
                await self.run_once(trigger_source="scheduled")
            except Exception as error:
                print(f"[apex] 定时同步失败：{error}")

    def _compute_next_run_at(self) -> datetime:
        now = datetime.now()
        next_run = now.replace(
            hour=self.schedule_hour,
            minute=self.schedule_minute,
            second=0,
            microsecond=0,
        )
        if next_run <= now:
            next_run += timedelta(days=1)
        return next_run
