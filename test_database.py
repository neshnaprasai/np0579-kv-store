import tempfile
import unittest
from pathlib import Path

from main import KeyValueStore


class TestDatabase(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "data.db")
        self.db = KeyValueStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_set_get(self):
        self.db.set("name", "Nesna")
        self.assertEqual(self.db.get("name"), "Nesna")
        self.db.set("name", "Updated")
        self.assertEqual(self.db.get("name"), "Updated")
        self.assertEqual(self.db.get("missing"), "NULL")

    def test_persistence(self):
        self.db.set("country", "Nepal")
        reopened = KeyValueStore(self.path)
        self.assertEqual(reopened.get("country"), "Nepal")

    def test_delete_exists(self):
        self.db.set("key", "value")
        self.assertEqual(self.db.exists("key"), 1)
        self.assertEqual(self.db.delete("key"), 1)
        self.assertEqual(self.db.exists("key"), 0)

    def test_multi_key(self):
        self.db.mset([["a", "1"], ["b", "2"]])
        self.assertEqual(
            self.db.mget(["a", "b", "c"]),
            ["1", "2", "NULL"]
        )

    def test_expiration(self):
        self.db.set("temp", "hello")
        self.assertEqual(self.db.ttl("temp"), -1)
        self.assertEqual(self.db.expire("temp", 0), 1)
        self.assertEqual(self.db.get("temp"), "NULL")
        self.assertEqual(self.db.ttl("temp"), -2)

    def test_range(self):
        self.db.set("apple", "red")
        self.db.set("banana", "yellow")
        self.db.set("zebra", "black")
        self.assertEqual(
            self.db.range_keys("apple", "banana"),
            ["apple", "banana"]
        )

    def test_abort(self):
        self.db.set("balance", "100")
        self.db.begin()
        self.db.set("balance", "200")
        self.db.abort()
        self.assertEqual(self.db.get("balance"), "100")

    def test_commit(self):
        self.db.begin()
        self.db.set("balance", "300")
        self.db.commit()
        reopened = KeyValueStore(self.path)
        self.assertEqual(reopened.get("balance"), "300")

    def test_hash(self):
        self.assertEqual(self.db.hset("user", "name", "Nesna"), 1)
        self.assertEqual(self.db.hget("user", "name"), "Nesna")
        self.assertEqual(
            self.db.hgetall("user"), ["name", "Nesna"]
        )

    def test_list(self):
        self.assertEqual(self.db.rpush("fruits", ["apple"]), 1)
        self.assertEqual(self.db.lpush("fruits", ["mango"]), 2)
        self.assertEqual(
            self.db.lrange("fruits", 0, -1),
            ["mango", "apple"]
        )

    def test_counters(self):
        self.db.set("counter", "10")
        self.assertEqual(self.db.incr("counter"), 11)
        self.assertEqual(self.db.decr("counter"), 10)

    def test_flushdb(self):
        self.db.set("key", "value")
        self.db.hset("user", "name", "Nesna")
        self.db.rpush("items", ["apple"])
        self.db.flushdb()
        reopened = KeyValueStore(self.path)
        self.assertEqual(reopened.exists("key"), 0)
        self.assertEqual(reopened.exists("user"), 0)
        self.assertEqual(reopened.exists("items"), 0)


if __name__ == "__main__":
    unittest.main()
