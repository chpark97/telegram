"""Crystal Miner - FastAPI Backend Server"""
import os
import json
import time
import hashlib
import hmac
from urllib.parse import unquote, parse_qs
from contextlib import asynccontextmanager

import aiosqlite
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DB_PATH = "crystal_miner.db"
BOT_TOKEN = os.getenv("BOT_TOKEN", "")


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                crystals REAL DEFAULT 0,
                total_crystals REAL DEFAULT 0,
                diamonds INTEGER DEFAULT 0,
                tap_power REAL DEFAULT 1,
                auto_power REAL DEFAULT 0,
                prestige_level INTEGER DEFAULT 0,
                prestige_bonus REAL DEFAULT 1.0,
                last_login TEXT DEFAULT '',
                login_streak INTEGER DEFAULT 0,
                upgrades TEXT DEFAULT '{}',
                created_at REAL DEFAULT 0,
                updated_at REAL DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                item_id TEXT,
                stars_amount INTEGER,
                telegram_charge_id TEXT,
                created_at REAL DEFAULT 0
            )
        """)
        await db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def validate_telegram_data(init_data: str) -> dict | None:
    """Validate Telegram Mini App init data."""
    if not BOT_TOKEN:
        # Dev mode: parse without validation
        parsed = parse_qs(init_data)
        user_data = parsed.get("user", [None])[0]
        if user_data:
            return json.loads(unquote(user_data))
        return None

    parsed = parse_qs(init_data)
    check_hash = parsed.get("hash", [None])[0]
    if not check_hash:
        return None

    data_check_list = []
    for key, values in sorted(parsed.items()):
        if key != "hash":
            data_check_list.append(f"{key}={values[0]}")
    data_check_string = "\n".join(data_check_list)

    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if computed_hash != check_hash:
        return None

    user_data = parsed.get("user", [None])[0]
    if user_data:
        return json.loads(unquote(user_data))
    return None


class SaveData(BaseModel):
    init_data: str
    crystals: float
    total_crystals: float
    diamonds: int
    tap_power: float
    auto_power: float
    prestige_level: int
    prestige_bonus: float
    upgrades: dict


class ClaimLoginReward(BaseModel):
    init_data: str


class PrestigeRequest(BaseModel):
    init_data: str


class PurchaseConfirm(BaseModel):
    user_id: int
    item_id: str
    stars_amount: int
    telegram_charge_id: str


@app.get("/")
async def serve_game():
    return FileResponse("index.html")


@app.post("/api/load")
async def load_game(request: Request):
    body = await request.json()
    init_data = body.get("init_data", "")
    user = validate_telegram_data(init_data)
    if not user:
        raise HTTPException(400, "Invalid init data")

    user_id = user["id"]
    username = user.get("first_name", "Player")

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()

        if not row:
            now = time.time()
            await db.execute(
                "INSERT INTO users (user_id, username, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (user_id, username, now, now),
            )
            await db.commit()
            return {
                "user_id": user_id,
                "username": username,
                "crystals": 0,
                "total_crystals": 0,
                "diamonds": 0,
                "tap_power": 1,
                "auto_power": 0,
                "prestige_level": 0,
                "prestige_bonus": 1.0,
                "login_streak": 0,
                "upgrades": {},
                "new_user": True,
            }

        # Calculate offline earnings
        offline_seconds = time.time() - dict(row)["updated_at"]
        offline_earnings = dict(row)["auto_power"] * min(offline_seconds, 8 * 3600)  # Max 8h

        return {
            "user_id": dict(row)["user_id"],
            "username": dict(row)["username"],
            "crystals": dict(row)["crystals"] + offline_earnings,
            "total_crystals": dict(row)["total_crystals"],
            "diamonds": dict(row)["diamonds"],
            "tap_power": dict(row)["tap_power"],
            "auto_power": dict(row)["auto_power"],
            "prestige_level": dict(row)["prestige_level"],
            "prestige_bonus": dict(row)["prestige_bonus"],
            "login_streak": dict(row)["login_streak"],
            "upgrades": json.loads(dict(row)["upgrades"]),
            "offline_earnings": offline_earnings,
            "new_user": False,
        }


@app.post("/api/save")
async def save_game(data: SaveData):
    user = validate_telegram_data(data.init_data)
    if not user:
        raise HTTPException(400, "Invalid init data")

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """UPDATE users SET crystals=?, total_crystals=?, diamonds=?,
               tap_power=?, auto_power=?, prestige_level=?, prestige_bonus=?,
               upgrades=?, updated_at=? WHERE user_id=?""",
            (
                data.crystals, data.total_crystals, data.diamonds,
                data.tap_power, data.auto_power, data.prestige_level,
                data.prestige_bonus, json.dumps(data.upgrades), time.time(),
                user["id"],
            ),
        )
        await db.commit()
    return {"ok": True}


@app.post("/api/daily")
async def claim_daily(data: ClaimLoginReward):
    user = validate_telegram_data(data.init_data)
    if not user:
        raise HTTPException(400, "Invalid init data")

    today = time.strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT last_login, login_streak, diamonds FROM users WHERE user_id=?",
            (user["id"],),
        )
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "User not found")

        row = dict(row)
        if row["last_login"] == today:
            return {"already_claimed": True, "streak": row["login_streak"]}

        yesterday = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
        new_streak = (row["login_streak"] + 1) if row["last_login"] == yesterday else 1
        reward_diamonds = min(new_streak, 7)  # 1~7 diamonds based on streak

        await db.execute(
            "UPDATE users SET last_login=?, login_streak=?, diamonds=? WHERE user_id=?",
            (today, new_streak, row["diamonds"] + reward_diamonds, user["id"]),
        )
        await db.commit()

    return {"streak": new_streak, "reward_diamonds": reward_diamonds}


@app.get("/api/leaderboard")
async def leaderboard():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT username, total_crystals, prestige_level FROM users ORDER BY total_crystals DESC LIMIT 50"
        )
        rows = await cursor.fetchall()
    return [
        {"rank": i + 1, "username": dict(r)["username"],
         "total_crystals": dict(r)["total_crystals"],
         "prestige_level": dict(r)["prestige_level"]}
        for i, r in enumerate(rows)
    ]


@app.post("/api/purchase")
async def confirm_purchase(data: PurchaseConfirm):
    """Called by bot after successful Stars payment."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO purchases (user_id, item_id, stars_amount, telegram_charge_id, created_at) VALUES (?,?,?,?,?)",
            (data.user_id, data.item_id, data.stars_amount, data.telegram_charge_id, time.time()),
        )

        # Apply purchase rewards
        rewards = {
            "diamond_10": 10,
            "diamond_50": 55,   # 10% bonus
            "diamond_100": 120,  # 20% bonus
            "starter_pack": 30,
            "vip_pass": 0,
        }
        diamond_reward = rewards.get(data.item_id, 0)
        if diamond_reward:
            await db.execute(
                "UPDATE users SET diamonds = diamonds + ? WHERE user_id = ?",
                (diamond_reward, data.user_id),
            )
        await db.commit()

    return {"ok": True}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
