import unittest
from unittest.mock import patch

import main


class HealthTests(unittest.TestCase):
    def test_dependencies(self):
        for db, cache in [(True, True), (False, True), (True, False), (False, False)]:
            with (
                self.subTest(db=db, cache=cache),
                patch(
                    "main.database_ready",
                    return_value=db,
                    side_effect=None if db else main.psycopg.OperationalError(),
                ),
                patch(
                    "main.cache_ready",
                    return_value=cache,
                    side_effect=None if cache else main.redis.ConnectionError(),
                ),
            ):
                response = main.Response()
                body = main.health(response)
                self.assertEqual(response.status_code, 200 if db and cache else 503)
                self.assertEqual(
                    body,
                    {
                        "ready": db and cache,
                        "services": {"PostgreSQL": db, "Redis": cache},
                    },
                )
