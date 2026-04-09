import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from time import monotonic

from .config import (
    get_backend_name,
    get_batch_size,
    get_batch_wait_ms,
    get_logging_interval_seconds,
    get_max_queue_size,
    get_request_timeout_seconds,
)
from .errors import (
    InferenceConfigError,
    InferenceQueueFullError,
    InferenceTimeoutError,
)
from .metrics import (
    observe_queue_depth,
    observe_queue_wait,
    record_batch,
    record_batch_failure,
    record_request_finished,
    record_request_started,
)

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PendingRequest:
    prompt: str
    max_tokens: int
    enqueued_at: float
    deadline: float
    future: asyncio.Future[str]


BatchGenerator = Callable[[list[str], list[int]], list[str]]


def _get_batch_generator() -> BatchGenerator:
    backend = get_backend_name()

    if backend == "transformers":
        from .transformers_backend import generate_batch as run_transformers

        return run_transformers

    if backend == "vllm":
        from .vllm_backend import generate_batch as run_vllm

        return run_vllm

    raise InferenceConfigError(
        "Invalid LLM_BACKEND value. Use one of: transformers, vllm."
    )


class InferenceService:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[PendingRequest] = asyncio.Queue(
            maxsize=get_max_queue_size()
        )
        self._batch_size = get_batch_size()
        self._batch_wait_seconds = get_batch_wait_ms() / 1000
        self._request_timeout_seconds = get_request_timeout_seconds()
        self._logging_interval_seconds = get_logging_interval_seconds()
        self._worker_task: asyncio.Task[None] | None = None
        self._metrics_task: asyncio.Task[None] | None = None
        self._processed_requests = 0
        self._started = False
        self._refresh_queue_metrics()

    async def start(self) -> None:
        if self._started:
            return

        self._worker_task = asyncio.create_task(self._run_worker(), name="inference-worker")
        self._metrics_task = asyncio.create_task(
            self._run_metrics_logger(),
            name="inference-metrics",
        )
        self._started = True

    async def stop(self) -> None:
        tasks = [task for task in (self._worker_task, self._metrics_task) if task is not None]
        for task in tasks:
            task.cancel()
        for task in tasks:
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._worker_task = None
        self._metrics_task = None
        self._started = False

    async def generate_text(
        self,
        prompt: str,
        max_tokens: int = 100,
        timeout_seconds: float | None = None,
    ) -> str:
        if not self._started:
            raise RuntimeError("Inference service has not been started.")

        effective_timeout = (
            self._request_timeout_seconds if timeout_seconds is None else timeout_seconds
        )
        deadline = monotonic() + effective_timeout
        loop = asyncio.get_running_loop()
        future: asyncio.Future[str] = loop.create_future()
        started_at = record_request_started()
        outcome = "success"
        request = PendingRequest(
            prompt=prompt,
            max_tokens=max_tokens,
            enqueued_at=monotonic(),
            deadline=deadline,
            future=future,
        )

        try:
            self._queue.put_nowait(request)
            self._refresh_queue_metrics()
        except asyncio.QueueFull as exc:
            outcome = "queue_full"
            record_request_finished(outcome, started_at)
            raise InferenceQueueFullError(
                "Inference queue is full. Try again later."
            ) from exc

        try:
            result = await self._await_result(future, deadline, effective_timeout)
        except InferenceTimeoutError:
            outcome = "timeout"
            raise
        except Exception:
            outcome = "error"
            raise
        finally:
            record_request_finished(outcome, started_at)

        return result

    def queue_depth(self) -> int:
        return self._queue.qsize()

    def max_queue_size(self) -> int:
        return self._queue.maxsize

    async def _run_worker(self) -> None:
        while True:
            first_request = await self._queue.get()
            self._refresh_queue_metrics()
            batch = await self._collect_batch(first_request)
            active_batch = self._filter_expired_requests(batch)

            if not active_batch:
                continue

            prompts = [request.prompt for request in active_batch]
            max_tokens = [request.max_tokens for request in active_batch]

            try:
                results = await asyncio.to_thread(_get_batch_generator(), prompts, max_tokens)
            except Exception as exc:
                self._fail_batch(active_batch, exc)
                continue

            self._complete_batch(active_batch, results)

            self._processed_requests += len(active_batch)

    async def _collect_batch(self, first_request: PendingRequest) -> list[PendingRequest]:
        batch = [first_request]
        batch_deadline = monotonic() + self._batch_wait_seconds

        while len(batch) < self._batch_size:
            remaining = batch_deadline - monotonic()
            if remaining <= 0:
                break

            try:
                next_request = await asyncio.wait_for(self._queue.get(), timeout=remaining)
            except asyncio.TimeoutError:
                break

            batch.append(next_request)
            self._refresh_queue_metrics()

        return batch

    def _filter_expired_requests(
        self, batch: list[PendingRequest]
    ) -> list[PendingRequest]:
        now = monotonic()
        active_batch: list[PendingRequest] = []

        for request in batch:
            if request.future.done():
                continue
            observe_queue_wait(now - request.enqueued_at)
            if request.deadline <= now:
                request.future.set_exception(
                    InferenceTimeoutError("Inference request timed out while waiting in queue.")
                )
                continue
            active_batch.append(request)

        return active_batch

    async def _run_metrics_logger(self) -> None:
        last_processed = 0

        while True:
            await asyncio.sleep(self._logging_interval_seconds)
            processed_delta = self._processed_requests - last_processed
            requests_per_second = processed_delta / self._logging_interval_seconds
            last_processed = self._processed_requests
            logger.info(
                "backend=%s queue_depth=%s requests_per_second=%.2f batch_size=%s",
                get_backend_name(),
                self.queue_depth(),
                requests_per_second,
                self._batch_size,
            )

    async def _await_result(
        self,
        future: asyncio.Future[str],
        deadline: float,
        effective_timeout: float,
    ) -> str:
        remaining = max(0.001, deadline - monotonic())
        try:
            return await asyncio.wait_for(future, timeout=remaining)
        except asyncio.TimeoutError as exc:
            if not future.done():
                future.cancel()
            raise InferenceTimeoutError(
                f"Inference request exceeded timeout of {effective_timeout:.2f}s."
            ) from exc

    def _fail_batch(self, batch: list[PendingRequest], exc: Exception) -> None:
        record_batch_failure()
        for request in batch:
            if not request.future.done():
                request.future.set_exception(exc)

    def _complete_batch(self, batch: list[PendingRequest], results: list[str]) -> None:
        record_batch(len(batch))
        for request, output in zip(batch, results):
            if not request.future.done():
                request.future.set_result(output)

    def _refresh_queue_metrics(self) -> None:
        observe_queue_depth(self.queue_depth(), self.max_queue_size())


@lru_cache(maxsize=1)
def get_inference_service() -> InferenceService:
    return InferenceService()


async def generate_text(
    prompt: str,
    max_tokens: int = 100,
    timeout_seconds: float | None = None,
) -> str:
    return await get_inference_service().generate_text(prompt, max_tokens, timeout_seconds)
