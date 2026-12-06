import json
import os
import sys
import time
from copy import deepcopy


class KeyValueStore:
    """Persistent key-value store using a linear index."""

    def __init__(self, filename="data.db"):
        self.filename = filename
        self.index = []
        self.expirations = []
        self.hashes = []
        self.lists = []
        self.in_transaction = False
        self.transaction_log = []
        self.saved_index = []
        self.saved_expirations = []
        self.saved_hashes = []
        self.saved_lists = []

        with open(self.filename, "a", encoding="utf-8"):
            pass

        self.load()

    def find(self, key):
        """Find the position of a key in the index."""
        for i, entry in enumerate(self.index):
            if entry[0] == key:
                return i
        return -1

    def update_index(self, key, value):
        self.remove_hash(key)
        self.remove_list(key)
        position = self.find(key)

        if position == -1:
            self.index.append([key, value])
        else:
            self.index[position][1] = value

    def remove_index(self, key):
        position = self.find(key)

        if position != -1:
            self.index.pop(position)

    def append_log(self, record):
        """Persist a record using append-only storage."""
        if self.in_transaction:
            self.transaction_log.append(record)
            return

        with open(self.filename, "a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")
            file.flush()
            os.fsync(file.fileno())

    def load(self):
        """Replay the saved log when the program starts."""
        with open(self.filename, "r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue

                record = json.loads(line)
                self.replay_record(record)

    def replay_record(self, record):
        if record[0] == "TRANSACTION" and len(record) == 3:
            for operation in record[1]:
                self.replay_record(operation)

        elif record[0] == "MSET":
            for key, value in record[1:]:
                self.update_index(key, value)
                self.clear_expiration(key)

        elif record[0] == "FLUSHDB" and len(record) == 3:
            self.clear_all()

        elif record[0] == "COUNTER" and len(record) == 4:
            self.update_index(record[1], record[2])
            if not record[3]:
                self.clear_expiration(record[1])

        elif len(record) == 2:
            key, value = record
            self.update_index(key, value)
            self.clear_expiration(key)

        elif record[0] == "SET":
            self.update_index(record[1], record[2])
            self.clear_expiration(record[1])

        elif record[0] == "DEL":
            self.remove_index(record[1])
            self.remove_hash(record[1])
            self.remove_list(record[1])
            self.clear_expiration(record[1])

        elif record[0] == "EXPIRE":
            self.set_expiration(record[1], record[2])

        elif record[0] == "LPOP":
            self.pop_list(record[1], left=True)
        elif record[0] == "RPOP":
            self.pop_list(record[1], left=False)

        elif record[0] == "HSET":
            self.update_hash(record[1], record[2], record[3])

        elif record[0] == "LPUSH":
            self.update_list(record[1], record[2], left=True)

        elif record[0] == "RPUSH":
            self.update_list(record[1], record[2], left=False)

    def set(self, key, value):
        self.append_log(["SET", key, value])
        self.update_index(key, value)
        self.clear_expiration(key)

    def get(self, key):
        position = self.find(key)

        if position == -1 or self.is_expired(key):
            return "NULL"

        return self.index[position][1]

    def delete(self, key):
        if not self.exists(key):
            return 0

        self.append_log(["DEL", key, None])
        self.remove_index(key)
        self.remove_hash(key)
        self.remove_list(key)
        self.clear_expiration(key)
        return 1

    def exists(self, key):
        return int(
            (self.find(key) != -1 or self.find_hash(key) != -1
             or self.find_list(key) != -1)
            and not self.is_expired(key)
        )

    def mset(self, pairs):
        self.append_log(["MSET", *pairs])

        for key, value in pairs:
            self.update_index(key, value)
            self.clear_expiration(key)

    def mget(self, keys):
        return [self.get(key) for key in keys]

    def clear_expiration(self, key):
        self.expirations = [
            entry for entry in self.expirations if entry[0] != key
        ]

    def set_expiration(self, key, deadline):
        self.clear_expiration(key)
        self.expirations.append([key, deadline])

    def is_expired(self, key):
        for saved_key, deadline in self.expirations:
            if saved_key == key:
                return time.time() >= deadline
        return False

    def expire(self, key, seconds):
        if not self.exists(key):
            return 0

        deadline = time.time() + seconds
        self.append_log(["EXPIRE", key, deadline])
        self.set_expiration(key, deadline)
        return 1

    def ttl(self, key):
        if not self.exists(key):
            return -2

        for saved_key, deadline in self.expirations:
            if saved_key == key:
                return max(0, int(deadline - time.time()))

        return -1

    def range_keys(self, start, end):
        keys = []

        for key, value in self.index + self.hashes + self.lists:
            if (start in ("", '""') or start <= key) and (
                end in ("", '""') or key <= end
            ) and not self.is_expired(key):
                if key not in keys:
                    keys.append(key)

        return sorted(keys)

    def find_hash(self, key):
        for i, entry in enumerate(self.hashes):
            if entry[0] == key:
                return i
        return -1

    def remove_hash(self, key):
        position = self.find_hash(key)

        if position != -1:
            self.hashes.pop(position)

    def update_hash(self, key, field, value):
        position = self.find_hash(key)

        if position == -1:
            self.hashes.append([key, [[field, value]]])
            return 1

        fields = self.hashes[position][1]

        for entry in fields:
            if entry[0] == field:
                entry[1] = value
                return 0

        fields.append([field, value])
        return 1

    def hset(self, key, field, value):
        if (self.find(key) != -1 or self.find_list(key) != -1) \
                and not self.is_expired(key):
            return "ERROR"

        if self.is_expired(key):
            self.append_log(["DEL", key, None])
            self.remove_index(key)
            self.remove_hash(key)
            self.remove_list(key)
            self.clear_expiration(key)

        self.append_log(["HSET", key, field, value])
        return self.update_hash(key, field, value)

    def hget(self, key, field):
        position = self.find_hash(key)

        if position == -1 or self.is_expired(key):
            return "NULL"

        for saved_field, value in self.hashes[position][1]:
            if saved_field == field:
                return value

        return "NULL"

    def hgetall(self, key):
        position = self.find_hash(key)

        if position == -1 or self.is_expired(key):
            return []

        result = []

        for field, value in self.hashes[position][1]:
            result.extend([field, value])

        return result

    def find_list(self, key):
        for i, entry in enumerate(self.lists):
            if entry[0] == key:
                return i
        return -1

    def remove_list(self, key):
        position = self.find_list(key)

        if position != -1:
            self.lists.pop(position)

    def update_list(self, key, values, left=False):
        position = self.find_list(key)

        if position == -1:
            self.lists.append([key, []])
            position = self.find_list(key)

        items = self.lists[position][1]

        for value in values:
            if left:
                items.insert(0, value)
            else:
                items.append(value)

        return len(items)

    def push(self, key, values, left=False):
        if not self.is_expired(key):
            if self.find(key) != -1 or self.find_hash(key) != -1:
                return "ERROR"

        if self.is_expired(key):
            self.append_log(["DEL", key, None])
            self.remove_index(key)
            self.remove_hash(key)
            self.remove_list(key)
            self.clear_expiration(key)

        command = "LPUSH" if left else "RPUSH"
        self.append_log([command, key, values])

        return self.update_list(key, values, left)

    def lpush(self, key, values):
        return self.push(key, values, left=True)

    def rpush(self, key, values):
        return self.push(key, values, left=False)

    def lrange(self, key, start, end):
        position = self.find_list(key)

        if position == -1 or self.is_expired(key):
            return []

        items = self.lists[position][1]
        length = len(items)

        if start < 0:
            start = length + start

        if end < 0:
            end = length + end

        start = max(0, start)
        end = min(length - 1, end)

        if start > end:
            return []

        return items[start:end + 1]

    def change_counter(self, key, amount):
        active = bool(self.exists(key))
        if active:
            position = self.find(key)
            if position == -1:
                return "ERROR"
            try:
                number = int(self.index[position][1])
            except ValueError:
                return "ERROR"
        else:
            number = 0

        number += amount
        record = ["COUNTER", key, str(number), active]
        self.append_log(record)
        self.replay_record(record)
        return number

    def incr(self, key):
        return self.change_counter(key, 1)

    def decr(self, key):
        return self.change_counter(key, -1)

    def clear_all(self):
        self.index = []
        self.hashes = []
        self.lists = []
        self.expirations = []

    def flushdb(self):
        self.append_log(["FLUSHDB", None, None])
        self.clear_all()
        return "OK"

    def pop_list(self, key, left=True):
        """Remove and return an item from either end of a list."""
        position = self.find_list(key)
        if position == -1:
            return ""
        items = self.lists[position][1]
        if not items:
            return ""
        value = items.pop(0 if left else -1)
        if not items:
            self.remove_list(key)
            self.clear_expiration(key)
        return value

    def lpop(self, key):
        """Remove the first item from a list."""
        if self.is_expired(key) or self.find_list(key) == -1:
            return ""
        self.append_log(["LPOP", key, None])
        return self.pop_list(key, left=True)

    def rpop(self, key):
        """Remove the last item from a list."""
        if self.is_expired(key) or self.find_list(key) == -1:
            return ""
        self.append_log(["RPOP", key, None])
        return self.pop_list(key, left=False)

    def begin(self):
        if self.in_transaction:
            return "ERROR"

        self.saved_index = deepcopy(self.index)
        self.saved_expirations = deepcopy(self.expirations)
        self.saved_hashes = deepcopy(self.hashes)
        self.saved_lists = deepcopy(self.lists)
        self.transaction_log = []
        self.in_transaction = True
        return "OK"

    def commit(self):
        if not self.in_transaction:
            return "ERROR"

        self.in_transaction = False
        self.append_log(["TRANSACTION", self.transaction_log, None])
        self.transaction_log = []
        self.saved_index = []
        self.saved_expirations = []
        self.saved_hashes = []
        self.saved_lists = []
        return "OK"

    def abort(self):
        if not self.in_transaction:
            return "ERROR"

        self.index = self.saved_index
        self.expirations = self.saved_expirations
        self.hashes = self.saved_hashes
        self.lists = self.saved_lists
        self.transaction_log = []
        self.saved_index = []
        self.saved_expirations = []
        self.saved_hashes = []
        self.saved_lists = []
        self.in_transaction = False
        return "OK"


def main():
    database = KeyValueStore()

    for line in sys.stdin:
        parts = line.strip().split()

        if not parts:
            continue

        command = parts[0].upper()

        if command == "SET" and len(parts) >= 3:
            database.set(parts[1], " ".join(parts[2:]))
            print("OK", flush=True)

        elif command == "GET" and len(parts) == 2:
            value = database.get(parts[1])
            print("" if value == "NULL" else value, flush=True)

        elif command == "DEL" and len(parts) == 2:
            print(database.delete(parts[1]), flush=True)

        elif command == "EXISTS" and len(parts) == 2:
            print(database.exists(parts[1]), flush=True)

        elif command == "MSET" and len(parts) >= 3 and len(parts) % 2 == 1:
            pairs = []

            for i in range(1, len(parts), 2):
                pairs.append([parts[i], parts[i + 1]])

            database.mset(pairs)

            print("OK", flush=True)

        elif command == "MGET" and len(parts) >= 2:
            for value in database.mget(parts[1:]):
                print("" if value == "NULL" else value, flush=True)

        elif command == "EXPIRE" and len(parts) == 3:
            try:
                print(database.expire(parts[1], int(parts[2])),
                      flush=True)
            except ValueError:
                print("ERROR", flush=True)

        elif command == "TTL" and len(parts) == 2:
            print(database.ttl(parts[1]), flush=True)

        elif command == "RANGE" and len(parts) == 3:
            for key in database.range_keys(parts[1], parts[2]):
                print(key, flush=True)
            print("END", flush=True)

        elif command == "HSET" and len(parts) >= 4:
            print(database.hset(
                parts[1], parts[2], " ".join(parts[3:])
            ), flush=True)

        elif command == "HGET" and len(parts) == 3:
            print(database.hget(parts[1], parts[2]),
                  flush=True)

        elif command == "HGETALL" and len(parts) == 2:
            print(" ".join(database.hgetall(parts[1])),
                  flush=True)

        elif command == "LPUSH" and len(parts) >= 3:
            print(database.lpush(parts[1], parts[2:]), flush=True)

        elif command == "RPUSH" and len(parts) >= 3:
            print(database.rpush(parts[1], parts[2:]), flush=True)

        elif command == "LRANGE" and len(parts) == 4:
            try:
                for value in database.lrange(
                    parts[1], int(parts[2]), int(parts[3])
                ):
                    print(value, flush=True)
                print("END", flush=True)
            except ValueError:
                print("ERROR", flush=True)

        elif command == "INCR" and len(parts) == 2:
            print(database.incr(parts[1]), flush=True)

        elif command == "DECR" and len(parts) == 2:
            print(database.decr(parts[1]), flush=True)

        elif command == "FLUSHDB" and len(parts) == 1:
            print(database.flushdb(), flush=True)

        elif command == "BEGIN" and len(parts) == 1:
            print(database.begin(), flush=True)

        elif command == "COMMIT" and len(parts) == 1:
            print(database.commit(), flush=True)

        elif command == "ABORT" and len(parts) == 1:
            print(database.abort(), flush=True)

        elif command == "LPOP" and len(parts) == 2:
            print(database.lpop(parts[1]), flush=True)

        elif command == "RPOP" and len(parts) == 2:
            print(database.rpop(parts[1]), flush=True)

        elif command == "EXIT":
            break

        else:
            print("ERROR", flush=True)


if __name__ == "__main__":
    main()
