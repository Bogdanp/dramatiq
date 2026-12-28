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
      pool(ClientPool): An optional pylibmc client pool to use.  If this
        is passed, all other connection params are ignored.
      pool_size(int): The size of the connection pool to use.
      **parameters: Connection parameters are passed directly to
        :class:`pylibmc.Client`.

    .. _Memcached: https://memcached.org
    """

    def __init__(self, *, pool=None, pool_size=8, **parameters):
        if pool is None:
            parameters.setdefault("behaviors", {"cas": True})
            pool = ClientPool(Client(**parameters), pool_size)
        self.pool = pool

    def add(self, key, value, ttl):
        with self.pool.reserve(block=True) as client:
            return client.add(key, value, time=int(ttl / 1000))

    def incr(self, key, amount, maximum, ttl):
        with self.pool.reserve(block=True) as client:
            value = client.incr(key, amount)
            if value > maximum:
                client.decr(key, amount)
                return False
            return True

    def decr(self, key, amount, minimum, ttl):
        ttl = int(ttl / 1000)
        with self.pool.reserve(block=True) as client:
            try:
                value = client.decr(key, amount)
                client.touch(key, time=ttl)
            except NotFound:
                return False
            return value >= minimum

    def incr_and_sum(self, key, keys, amount, maximum, ttl):
        ttl = int(ttl / 1000)
        with self.pool.reserve(block=True) as client:
            while True:
                try:
                    value, cas = client.gets(key)
                except NotFound:
                    value, cas = 0, None
                    client.add(key, value, time=ttl)
                    continue

                if value + amount > maximum:
                    return False

                total = amount
                for k, v in client.get_multi(keys()).items():
                    if k != key:
                        total += v

                if total > maximum:
                    return False

                if client.cas(key, value + amount, cas, time=ttl):
                    return True
