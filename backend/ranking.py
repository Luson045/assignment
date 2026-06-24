
def _normalize(values: list[float]) -> list[float]:
    min_v = min(values)
    max_v = max(values)
    if max_v == min_v:
        return [1.0] * len(values)
    return [(v - min_v) / (max_v - min_v) for v in values]


def compute_rankings(users: list[dict]) -> list[dict]:
    if not users:
        return []

    balances = [u["balance"] for u in users]
    credits = [u["totalCredits"] for u in users]
    counts = [u["transactionCount"] for u in users]

    norm_balance = _normalize(balances)
    norm_credits = _normalize(credits)
    norm_counts = _normalize(counts)

    WEIGHT_BALANCE = 0.40
    WEIGHT_CREDITS = 0.35
    WEIGHT_COUNT = 0.25

    scored = []
    for i, user in enumerate(users):
        score = (
            norm_balance[i] * WEIGHT_BALANCE
            + norm_credits[i] * WEIGHT_CREDITS
            + norm_counts[i] * WEIGHT_COUNT
        )
        scored.append({
            "rank": 0,
            "userId": user["userId"],
            "score": round(score, 4),
            "balance": user["balance"],
            "totalCredits": user["totalCredits"],
            "transactionCount": user["transactionCount"],
        })

    scored.sort(key=lambda x: x["score"], reverse=True)

    for i, entry in enumerate(scored):
        entry["rank"] = i + 1

    return scored
