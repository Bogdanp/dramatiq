# This file is a part of Dramatiq.
#
# Copyright (C) 2017,2018 CLEARTYPE SRL <bogdan@cleartype.io>
#
# Dramatiq is free software; you can redistribute it and/or modify it
# under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or (at
# your option) any later version.
#
# Dramatiq is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
# FITNESS FOR A PARTICULAR PURPOSE. See the GNU Lesser General Public
# License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

from __future__ import annotations

from pylibmc import Client, ClientPool, NotFound

from ..backend import RateLimiterBackend


class MemcachedBackend(RateLimiterBackend):
    """A rate limiter backend for Memcached_.

    Examples:

      >>> from dramatiq.rate_limits.backends import MemcachedBackend
      >>> backend = MemcachedBackend(servers=["127.0.0.1"], binary=True)

    Parameters:
      pool(ClientPool): An optional pylibmc client pool to use.  If
        this is passed, all other connection params are ignored.
      pool_size(int): The size of the connection pool to use.
      **kwargs: Connection parameters are passed directly to
        :class:`pylibmc.Client`.

    .. _Memcached: https://memcached.org
    """

    def __init__(self, *, pool=None, pool_size=8, **kwargs):
        if pool is None:
            pool = ClientPool(Client(**kwargs), pool_size)
        self.pool = pool

    def add(self, key, value, ttl):
        with self.pool.reserve(block=True) as client:
            return client.add(key, value, time=int(ttl / 1000))

    def incr(self, key, amount, maximum, ttl):
        with self.pool.reserve(block=True) as client:
            try:
                value = client.incr(key, amount)
            except NotFound:
                client.add(key, amount, time=int(ttl / 1000))
                value = amount

            if value > maximum:
                client.decr(key, amount)
                return False
            return True

    def decr(self, key, amount):
        with self.pool.reserve(block=True) as client:
            try:
                client.decr(key, amount)
            except NotFound:
                pass

    def wait(self, key, timeout):
        raise NotImplementedError

    def wait_notify(self, key, ttl):
        raise NotImplementedError
