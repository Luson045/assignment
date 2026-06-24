# Transaction Ranking API
This is a simple backend service with a simple frontend demonstrating API design, data consistency, validation, and fair ranking logic.

## Project Structure
```
project/
  backend/
    main.py #FastAPI app
    store.py #in memory data store with threading lock
    ranking.py
    requirements.txt
  frontend/
    index.html
  README.md
```

## How to run the project

### Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
The API access point: `http://localhost:8000`. 

### Frontend
Open `frontend/index.html` directly in a browser, or serve it with any static file server
The frontend is accessing backend at port 8000 localhost, so it must be ensure that backend is running at port 8000 only.

## How each API works

### POST /transaction
Creates a new transaction for a users

**Request body:**
```json
{
  "userId": "johndoe",
  "amount": 500.00,
  "type": "credit",
  "idempotencyKey": "unique-key-123"
}
```

**Validation rules:**
- `userId` must be a non-empty string
- `amount` must be greater than 0 and at most 1,000,000
- `type` must be either `"credit"` or `"debit"`
- `idempotencyKey` must be a non-empty string
- Debit transactions fail if the user has insufficient balance

**Responses:**
- `200` with `status: "success"` on a new transaction
- `200` with `status: "duplicate"` if the idempotency key was already used
- `400` on validation errors or insufficient balance
- `422` on malformed request body

### GET /summary/:userId
Returns aggregated stats and the 5 most recent transactions for a user.

**Example response:**
```json
{
  "userId": "johndoe",
  "balance": 1200.00,
  "totalCredits": 1500.00,
  "totalDebits": 300.00,
  "transactionCount": 8,
  "lastActivity": "2024-01-15T10:30:00",
  "recentTransactions": []
}
```
- `404` if the userId does not exist

### GET /ranking
Returns all users ranked by composite score, highest first.

**Example response:**
```json
{
  "rankings": [
    {
      "rank": 1,
      "userId": "johndoe",
      "score": 0.8731,
      "balance": 1200.00,
      "totalCredits": 1500.00,
      "transactionCount": 8
    }
  ]
}
```

## How ranking is calculated
Each user gets a composite score from three factors:

| Factor | Weight | Reason |
|---|---|---|
| Net balance | 40% | Reflects real financial health |
| Total credits | 35% | Rewards high volume of incoming funds |
| Transaction count | 25% | Rewards activity, but lowest weight |

**Steps:**
1. Each factor is min-max normalized across all users[0-1]
2. Weighted sum produces the composite score.
3. Users are sorted descending by score, assigned rank 1, 2, 3, ...

**Abuse prevention:**
- Transaction count carries the least weight, so spamming tiny transactions gives minimal ranking benefit.
- Debit transactions reduce balance, so draining a balance to inflate transaction count is self-defeating.
- Amount is capped at 1,000,000 per transaction to prevent single-transaction score manipulation.

## How Duplicate Requests are Prevented
Every transaction request requires an `idempotencyKey` (a unique string chosen by the client). Before processing:

1. The backend checks if the key already exists in a `seen_keys` set.
2. If it does, it returns `status: "duplicate"` without applying any changes.
3. If it does not, it processes the transaction and adds the key to `seen_keys`.

This check and write happen inside a lock, so concurrent requests with the same key cannot both succeed.


## How Concurrency is Handled
All reads and writes to shared state (users, transactions, seen_keys) are wrapped in a single `threading.Lock`. This ensures:

- No two transactions can interleave and corrupt a user's balance.
- The duplicate-check and transaction-write are atomic.
- Concurrent requests for the same user are serialized safely.


## Data Model
No database is used and all data lives in python objects in `store.py` and resets on server restart
**User record:**
```python
{
  "userId": "alice",
  "balance": 1200.00,
  "totalCredits": 1500.00,
  "totalDebits": 300.00,
  "transactionCount": 8,
  "lastActivity": "2024-01-15T10:30:00"
}
```

**Transaction record:**
```python
{
  "txnId": "uuid-string",
  "userId": "alice",
  "amount": 500.00,
  "type": "credit",
  "timestamp": "2024-01-15T10:30:00"
}
```

## Notes

- Data is in-memory and does not persist across server restarts. We can use a database system instead to store actual data across sessions.
- Idempotency keys are stored in memory as a set for simplicity. In production, it would be stored in a database with a TTL.
- CORS is set to allow all origins for development convenience.
