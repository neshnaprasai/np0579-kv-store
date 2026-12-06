# Simple Key-Value Store

**Author:** Nesna Prasai  
**EUID:** np0579

## Project Description

This project implements a persistent key-value database in Python. It uses a custom linear index and append-only disk storage without relying on Python dictionaries for database indexing.

## Features

- Basic operations: SET, GET, DEL, EXISTS
- Multi-key operations: MSET, MGET
- Expiration: EXPIRE, TTL
- Range queries: RANGE
- Transactions: BEGIN, COMMIT, ABORT
- Hash operations: HSET, HGET, HGETALL
- List operations: LPUSH, RPUSH, LRANGE
- Counters: INCR, DECR
- Database clearing: FLUSHDB
- Program termination: EXIT

## Requirements

- Python 3
- No external runtime dependencies

## Running the Database

```bash
python3 main.py
```

## Example Usage

```text
SET name Nesna
GET name
SET counter 10
INCR counter
EXIT
```

## Persistent Storage

Database operations are saved in an append-only data.db file. When the program restarts, saved operations are replayed to reconstruct the database.

## Transactions

BEGIN starts a transaction, COMMIT saves its changes, and ABORT restores the previous database state.

## Running Tests

```bash
python3 -m unittest -v
```

Tests use temporary database files to avoid modifying existing user data.

## Continuous Integration

GitHub Actions is configured to run automated tests and linting on pushes and pull requests.