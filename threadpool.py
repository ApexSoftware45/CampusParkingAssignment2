from __future__ import annotations

import queue
import threading
from typing import Callable, Any, Optional


class BoundedThreadPool:
    """
    A small, explicit bounded thread pool:
      - work queue is bounded => gives a clear back-pressure lever
      - submit() returns False if saturated
    """

    def __init__(self, num_workers: int, max_queue_size: int):
        self._q: "queue.Queue[Optional[Callable[[], Any]]]" = queue.Queue(maxsize=max_queue_size)
        self._workers = []
        self._stop = threading.Event()

        for i in range(int(num_workers)):
            t = threading.Thread(target=self._worker, name=f"worker-{i}", daemon=True)
            t.start()
            self._workers.append(t)

    def submit(self, fn: Callable[[], Any]) -> bool:
        if self._stop.is_set():
            return False
        try:
            self._q.put_nowait(fn)
            return True
        except queue.Full:
            return False

    def _worker(self) -> None:
        while not self._stop.is_set():
            try:
                fn = self._q.get(timeout=0.5)
            except queue.Empty:
                continue
            if fn is None:
                self._q.task_done()
                break
            try:
                fn()
            finally:
                self._q.task_done()

    def shutdown(self) -> None:
        self._stop.set()
        for _ in self._workers:
            try:
                self._q.put_nowait(None)
            except queue.Full:
                # If full, just block a bit to ensure sentinel delivery
                self._q.put(None)
        for t in self._workers:
            t.join(timeout=2.0)