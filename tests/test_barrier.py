from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from dramatiq.rate_limits import Barrier
from dramatiq.rate_limits.backends import StubBackend


def test_barrier(rate_limiter_backend):
    # Given that I have a barrier of two parties
    barrier = Barrier(rate_limiter_backend, "sequential-barrier", ttl=30000)
    assert barrier.create(parties=2)

    # When I try to recreate it
    # Then that should return False
    assert not barrier.create(parties=10)

    # The first party to wait should get back False
    assert not barrier.wait(block=False)

    # The second party to wait should get back True
    assert barrier.wait(block=False)


def test_barriers_can_block(rate_limiter_backend):
    # Given that I have a barrier of two parties
    barrier = Barrier(rate_limiter_backend, "sequential-barrier", ttl=30000)
    assert barrier.create(parties=2)

    # And I have a worker function that waits on the barrier and writes its timestamp
    times = []

    def worker():
        time.sleep(0.1)
        assert barrier.wait(timeout=2000)
        times.append(time.monotonic())

    try:
        # When I run those workers
        with ThreadPoolExecutor(max_workers=8) as e:
            for future in [e.submit(worker), e.submit(worker)]:
                future.result()
    except NotImplementedError:
        pytest.skip("Waiting is not supported under this backend.")

    # Then their execution times should be really close to one another
    assert abs(times[0] - times[1]) <= 0.01


def test_barriers_can_timeout(rate_limiter_backend):
    # Given that I have a barrier of two parties
    barrier = Barrier(rate_limiter_backend, "sequential-barrier", ttl=30000)
    assert barrier.create(parties=2)

    try:
        # When I wait on the barrier with a timeout
        # Then I should get False back
        assert not barrier.wait(timeout=1000)
    except NotImplementedError:
        pytest.skip("Waiting is not supported under this backend.")


def test_stub_backend_wait_after_notify():
    # Given a stub backend that was notified before anyone waited
    backend = StubBackend()
    backend.wait_notify("barrier@events", ttl=30000)

    # When a party waits afterwards
    # Then it should see the notification instead of timing out
    assert backend.wait("barrier@events", timeout=1000)
    assert backend.wait("barrier@events", timeout=None)


def test_stub_backend_wait_times_out_without_notify():
    backend = StubBackend()
    assert not backend.wait("barrier@events", timeout=100)


def test_stub_backend_notification_expires():
    backend = StubBackend()
    backend.wait_notify("barrier@events", ttl=50)
    time.sleep(0.08)
    assert not backend.wait("barrier@events", timeout=100)
