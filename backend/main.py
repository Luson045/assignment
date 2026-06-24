from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator
from typing import Optional
import threading
import time
import uuid
from datetime import datetime

from store import store
from ranking import compute_rankings

app = FastAPI(title="Transaction Ranking API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TransactionRequest(BaseModel):
    userId: str
    amount: float
    type: str
    idempotencyKey: str

    @field_validator("userId")
    @classmethod
    def user_id_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("userId cannot be empty")
        return v.strip()

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v):
        if v <= 0:
            raise ValueError("amount must be greater than zero")
        if v > 1_000_000:
            raise ValueError("amount exceeds maximum allowed value")
        return round(v, 2)

    @field_validator("type")
    @classmethod
    def type_valid(cls, v):
        allowed = {"credit", "debit"}
        if v not in allowed:
            raise ValueError(f"type must be one of {allowed}")
        return v

    @field_validator("idempotencyKey")
    @classmethod
    def key_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("idempotencyKey cannot be empty")
        return v.strip()


@app.post("/transaction")
def post_transaction(req: TransactionRequest):
    with store.lock:
        if req.idempotencyKey in store.seen_keys:
            return {"status": "duplicate", "message": "Transaction already processed"}

        user = store.users.setdefault(req.userId, {
            "userId": req.userId,
            "balance": 0.0,
            "totalCredits": 0.0,
            "totalDebits": 0.0,
            "transactionCount": 0,
            "lastActivity": None,
        })

        if req.type == "debit" and user["balance"] < req.amount:
            raise HTTPException(status_code=400, detail="Insufficient balance")

        if req.type == "credit":
            user["balance"] = round(user["balance"] + req.amount, 2)
            user["totalCredits"] = round(user["totalCredits"] + req.amount, 2)
        else:
            user["balance"] = round(user["balance"] - req.amount, 2)
            user["totalDebits"] = round(user["totalDebits"] + req.amount, 2)

        user["transactionCount"] += 1
        user["lastActivity"] = datetime.utcnow().isoformat()

        txn = {
            "txnId": str(uuid.uuid4()),
            "userId": req.userId,
            "amount": req.amount,
            "type": req.type,
            "timestamp": user["lastActivity"],
        }
        store.transactions.append(txn)
        store.seen_keys.add(req.idempotencyKey)

    return {"status": "success", "transaction": txn}


@app.get("/summary/{userId}")
def get_summary(userId: str):
    with store.lock:
        user = store.users.get(userId)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        user_txns = [t for t in store.transactions if t["userId"] == userId]

    return {
        "userId": userId,
        "balance": user["balance"],
        "totalCredits": user["totalCredits"],
        "totalDebits": user["totalDebits"],
        "transactionCount": user["transactionCount"],
        "lastActivity": user["lastActivity"],
        "recentTransactions": sorted(user_txns, key=lambda t: t["timestamp"], reverse=True)[:5],
    }


@app.get("/ranking")
def get_ranking():
    with store.lock:
        users = list(store.users.values())

    rankings = compute_rankings(users)
    return {"rankings": rankings}
