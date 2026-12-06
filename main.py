
import json
import os
import sys


class KeyValueStore:
    """Persistent key-value store using a linear index."""

    def __init__(self, filename="data.db"):
        self.filename = filename
        self.index = []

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

                if len(record) == 2:
                    key, value = record
                    self.update_index(key, value)

                elif record[0] == "SET":
                    self.update_index(record[1], record[2])

                elif record[0] == "DEL":
                    self.remove_index(record[1])

                elif record[0] == "MSET":
                    for key, value in record[1:]:
                        self.update_index(key, value)

    def set(self, key, value):
        self.append_log(["SET", key, value])
        self.update_index(key, value)

    def get(self, key):
        position = self.find(key)

        if position == -1:
            return "NULL"

        return self.index[position][1]

    def delete(self, key):
        if self.find(key) == -1:
            return 0

        self.append_log(["DEL", key, None])
        self.remove_index(key)
        return 1

    def exists(self, key):
        return int(self.find(key) != -1)

    def mset(self, pairs):
        self.append_log(["MSET", *pairs, []])

        for key, value in pairs:
            self.update_index(key, value)

    def mget(self, keys):
        return [self.get(key) for key in keys]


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
            print(database.get(parts[1]), flush=True)

        elif command == "DEL" and len(parts) == 2:
            print(database.delete(parts[1]), flush=True)

        elif command == "EXISTS" and len(parts) == 2:
            print(database.exists(parts[1]), flush=True)

        elif command == "MSET" and len(parts) >= 3 and len(parts) % 2 == 1:
            pairs = []

            for i in range(1, len(parts), 2):
                pairs.append([parts[i], parts[i + 1]])

            for key, value in pairs:
                database.set(key, value)

            print("OK", flush=True)

        elif command == "MGET" and len(parts) >= 2:
            print(" ".join(database.mget(parts[1:])), flush=True)

        elif command == "EXIT":
            break

        else:
            print("ERROR", flush=True)


if __name__ == "__main__":
    main()
