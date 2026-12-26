"""FastAPI: /pay со счётчиком списаний, клиент с ретраями и Idempotency-Key.

Запуск демо:      python pay_idempotency_demo.py
Запуск сервера:   uvicorn pay_idempotency_demo:app --reload
Зависимости:      pip install fastapi uvicorn httpx
"""

import asyncio
import sys
import time
import warnings
from dataclasses import dataclass, field

warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

sys.stdout.reconfigure(encoding="utf-8")


class PayRequest(BaseModel):
    amount: int = Field(gt=0)


@dataclass
class PayState:
    debit_count: int = 0          # счётчик списаний
    balance: int = 1000           # «баланс» для наглядности
    fail_first: int = 0           # имитация: после скольких списаний «терять» ответ (503)
    idempotency_enabled: bool = False
    cache: dict[str, tuple[str, dict]] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


def create_app(*, idempotency_enabled: bool = False, fail_first: int = 0) -> FastAPI:
    app = FastAPI()
    app.state.pay = PayState(
        fail_first=fail_first,
        idempotency_enabled=idempotency_enabled,
    )

    @app.get("/state")
    async def state():
        s = app.state.pay
        return {"debit_count": s.debit_count, "balance": s.balance}

    @app.post("/pay")
    async def pay(req: PayRequest, request: Request, response: Response):
        s: PayState = request.app.state.pay
        key = request.headers.get("Idempotency-Key")
        fingerprint = f"amount={req.amount}"

        if s.idempotency_enabled and not key:
            raise HTTPException(400, "Idempotency-Key header is required")

        # asyncio.Lock делает проверку + списание атомарными внутри одного процесса
        async with s.lock:
            if s.idempotency_enabled:
                cached = s.cache.get(key)
                if cached is not None:
                    saved_fp, saved_body = cached
                    if saved_fp != fingerprint:
                        raise HTTPException(409, "Idempotency-Key reused with different amount")
                    response.headers["Idempotent-Replay"] = "true"
                    return saved_body

            # Списание
            s.debit_count += 1
            s.balance -= req.amount
            body = {"debit_count": s.debit_count, "balance": s.balance, "charged": req.amount}

            # Ключевой момент: запись результата по ключу происходит ВМЕСТЕ со списанием,
            # до возврата ответа, а не после успешной доставки ответа клиенту.
            if s.idempotency_enabled:
                s.cache[key] = (fingerprint, body)

            # Имитация сбоя после списания: сервер уже списал деньги, но ответ не дошёл
            if s.fail_first > 0:
                s.fail_first -= 1
                raise HTTPException(503, "temporary failure AFTER debit (response lost)")

            return body

    return app


# Для запуска через uvicorn
app = create_app(idempotency_enabled=True)


def pay_with_retries(
    client: TestClient,
    amount: int,
    key: str | None = None,
    max_attempts: int = 3,
) -> httpx.Response:
    """Клиент повторяет запрос только при 5xx / сетевых ошибках, не при 4xx."""
    headers = {"Idempotency-Key": key} if key else {}
    last = None
    for attempt in range(1, max_attempts + 1):
        try:
            last = client.post("/pay", json={"amount": amount}, headers=headers)
        except httpx.TransportError as exc:
            print(f"   попытка {attempt}: сетевая ошибка {type(exc).__name__}")
            time.sleep(0.01 * attempt)
            continue

        replay = last.headers.get("Idempotent-Replay", "-")
        print(f"   попытка {attempt}: HTTP {last.status_code}, replay={replay}, {last.json()}")
        if last.status_code < 500:
            return last
        time.sleep(0.01 * attempt)  # в проде: exponential backoff + jitter
    return last


if __name__ == "__main__":
    print("=== 1) Без идемпотентности: ретрай списывает дважды ===")
    app1 = create_app(idempotency_enabled=False, fail_first=1)
    with TestClient(app1) as client:
        pay_with_retries(client, amount=100)
        print("   /state:", client.get("/state").json())

    print("\n=== 2) С Idempotency-Key: ретрай не списывает повторно ===")
    app2 = create_app(idempotency_enabled=True, fail_first=1)
    with TestClient(app2) as client:
        key = "order-42"
        pay_with_retries(client, amount=100, key=key)
        print("   /state:", client.get("/state").json())

        print("\n   повтор того же запроса через минуту (с тем же ключом):")
        r = client.post("/pay", json={"amount": 100}, headers={"Idempotency-Key": key})
        print(f"   HTTP {r.status_code}, replay={r.headers.get('Idempotent-Replay')}, {r.json()}")
        print("   /state:", client.get("/state").json())

        print("\n   тот же ключ, но другая сумма:")
        r = client.post("/pay", json={"amount": 200}, headers={"Idempotency-Key": key})
        print(f"   HTTP {r.status_code}, {r.json()}")

        print("\n   новый ключ -> новое списание:")
        r = client.post("/pay", json={"amount": 50}, headers={"Idempotency-Key": "order-43"})
        print(f"   HTTP {r.status_code}, {r.json()}")
        print("   /state:", client.get("/state").json())
