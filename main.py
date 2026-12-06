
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

    def load(self):
        """Replay the saved log when the program starts."""
        with open(self.filename, "r", encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    key, value = json.loads(line)
                    self.update_index(key, value)

    def set(self, key, value):
        """Append a write to disk and update the index."""
        with open(self.filename, "a", encoding="utf-8") as file:
            file.write(json.dumps([key, value]) + "\n")
            file.flush()
            os.fsync(file.fileno())

        self.update_index(key, value)

    def get(self, key):
        position = self.find(key)

        if position == -1:
            return "NULL"

        return self.index[position][1]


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

        elif command == "EXIT":
            break

        else:
            print("ERROR", flush=True)


if __name__ == "__main__":
    main()
