"""FastAPI backend untuk Space Fighter."""

import base64
import hashlib
import hmac
import os
import re
import secrets
import time
from datetime import date
from pathlib import Path
from typing import List

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from urllib.parse import urlparse
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from . import models, schemas
from .database import SessionLocal, get_db, init_db
from .game_logic import daily_seed, validate_run
from .security import (
    generate_recovery_code,
    hash_password,
    normalize_recovery_code,
    verify_password,
)

app = FastAPI(title="Space Fighter API", version="1.0.0")

# Saat di-deploy, frontend dan API bisa satu origin. FRONTEND_ORIGIN dipakai
# hanya jika frontend di-host di domain berbeda. Default:* untuk kemudahan dev.
_origins = [o.strip() for o in os.getenv("FRONTEND_ORIGIN", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins or ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

SEED_ITEMS = [
    {
        "code": "shield",
        "name": "Pelindung Ekstra",
        "description": "Menambah 1 nyawa di awal permainan.",
        "price": 150,
    },
    {
        "code": "rapid",
        "name": "Rapid Fire",
        "description": "Kecepatan tembak naik 40% selama satu run.",
        "price": 250,
    },
    # Pesawat premium: dibeli dari Shop, kepemilikan tercatat di inventory.
    {
        "code": "ship_spectre",
        "name": "SPECTRE (Pesawat)",
        "description": "Mata-mata kecil & sangat lincah. Bola api damage x1.4.",
        "price": 600,
    },
    {
        "code": "ship_nova",
        "name": "NOVA (Pesawat)",
        "description": "Interceptor sayap lebar bercahaya. Bola api damage x1.7.",
        "price": 1000,
    },
    {
        "code": "ship_titan",
        "name": "TITAN (Pesawat)",
        "description": "Kapaltempur besar 4 mesin. Bola api damage x2.",
        "price": 1600,
    },
    {
        "code": "ship_crimson",
        "name": "CRIMSON (Pesawat)",
        "description": "Interceptor merah menyala. Cepat & tajam.",
        "price": 700,
    },
    {
        "code": "ship_azure",
        "name": "AZURE (Pesawat)",
        "description": "Fighter biru elektrik. Manuver stabil.",
        "price": 700,
    },
    {
        "code": "ship_solar",
        "name": "SOLAR (Pesawat)",
        "description": "Pesawat kuning surya. Bola api lebih bertenaga.",
        "price": 900,
    },
    {
        "code": "ship_rose",
        "name": "ROSE (Pesawat)",
        "description": "Fighter pink neon. Ringan dan lincah.",
        "price": 800,
    },
    {
        "code": "ship_juggernaut",
        "name": "JUGGERNAUT (Pesawat)",
        "description": "Merah-hijau, ukuran 150%, 10 peluru, damage ×4. Paling mahal.",
        "price": 2000,
    },
]

# Akun admin tunggal. Bisa diganti lewat environment variable tanpa edit kode.
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
ADMIN_DISPLAY_NAME = os.getenv("ADMIN_DISPLAY_NAME", "Administrator")
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "space-fighter-ubah-secret-ini")
ADMIN_TOKEN_TTL = 86400  # 24 jam
try:
    ADMIN_COINS = int(os.getenv("ADMIN_COINS", "1000000000"))
except ValueError:
    ADMIN_COINS = 1_000_000_000


def ensure_admin_coins(admin: models.Player, db: Session) -> None:
    """Pastikan dompet admin minimal 1 miliar koin."""
    if admin.coins < ADMIN_COINS:
        admin.coins = ADMIN_COINS
        db.commit()


def make_admin_token(player_id: int) -> str:
    payload = f"{player_id}:{int(time.time()) + ADMIN_TOKEN_TTL}"
    signature = hmac.new(ADMIN_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}:{signature}".encode()).decode()


def parse_admin_token(token: str):
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        player_id, expires, signature = raw.rsplit(":", 2)
        payload = f"{player_id}:{expires}"
        expected = hmac.new(ADMIN_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        if int(expires) < int(time.time()):
            return None
        return int(player_id)
    except Exception:
        return None


def require_admin(
    x_admin_token: str = Header(...), db: Session = Depends(get_db)
) -> models.Player:
    """Semua endpoint admin harus membawa header X-Admin-Token."""
    player_id = parse_admin_token(x_admin_token)
    if not player_id:
        raise HTTPException(status_code=401, detail="Token admin tidak valid atau expired.")
    admin = (
        db.query(models.Player)
        .filter(models.Player.id == player_id, models.Player.is_admin.is_(True))
        .first()
    )
    if not admin:
        raise HTTPException(status_code=401, detail="Akses admin ditolak.")
    return admin


@app.on_event("startup")
def on_startup():
    init_db()
    db = SessionLocal()
    try:
        for data in SEED_ITEMS:
            item = db.query(models.Item).filter_by(code=data["code"]).first()
            if not item:
                db.add(models.Item(**data))
            else:
                # Deskripsi/harga bisa berubah saat fitur baru ditambahkan.
                item.name = data["name"]
                item.description = data["description"]
                item.price = data["price"]

        # Pastikan hanya ada satu akun admin.
        others = (
            db.query(models.Player)
            .filter(
                models.Player.is_admin.is_(True),
                models.Player.username != ADMIN_USERNAME,
            )
            .all()
        )
        for other in others:
            other.is_admin = False

        admin = db.query(models.Player).filter_by(username=ADMIN_USERNAME).first()
        if not admin:
            db.add(
                models.Player(
                    username=ADMIN_USERNAME,
                    display_name=ADMIN_DISPLAY_NAME,
                    password_hash=hash_password(ADMIN_PASSWORD),
                    is_admin=True,
                    coins=ADMIN_COINS,
                )
            )
        else:
            admin.is_admin = True
            admin.password_hash = hash_password(ADMIN_PASSWORD)
            ensure_admin_coins(admin, db)
        db.commit()
    finally:
        db.close()


def get_player_or_404(db: Session, player_id: int) -> models.Player:
    player = db.query(models.Player).filter(models.Player.id == player_id).first()
    if not player:
        raise HTTPException(status_code=404, detail="Pemain tidak ditemukan.")
    return player


def ensure_not_blocked(player: models.Player) -> None:
    if player.is_blocked:
        raise HTTPException(
            status_code=403, detail="Akun kamu diblokir admin. Hubungi pemilik game."
        )


# ---------- AUTH & PLAYER ----------

def normalize_email(value: str) -> str:
    return value.strip().lower()


def make_username(email: str) -> str:
    base = re.sub(r"[^a-z0-9_]", "", email.split("@")[0].lower())
    return (base[:44] or "pilot") + secrets.token_hex(2)


def find_player_by_identifier(db: Session, identifier: str):
    ident = (identifier or "").strip().lower()
    if not ident:
        return None
    return (
        db.query(models.Player)
        .filter(
            or_(
                func.lower(models.Player.email) == ident,
                func.lower(models.Player.username) == ident,
            )
        )
        .first()
    )


@app.post("/api/players/register", response_model=schemas.PlayerRegisterOut)
def register(payload: schemas.PlayerCreate, db: Session = Depends(get_db)):
    email = normalize_email(payload.email)
    if db.query(models.Player).filter(func.lower(models.Player.email) == email).first():
        raise HTTPException(status_code=400, detail="Email sudah terdaftar.")

    username = (payload.username or "").strip() or make_username(email)
    if db.query(models.Player).filter(func.lower(models.Player.username) == username.lower()).first():
        raise HTTPException(status_code=400, detail="Username sudah dipakai.")

    recovery_code = generate_recovery_code()
    player = models.Player(
        username=username,
        email=email,
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        recovery_code_hash=hash_password(normalize_recovery_code(recovery_code)),
    )
    db.add(player)
    db.commit()
    db.refresh(player)

    result = schemas.PlayerRegisterOut.model_validate(player)
    result.recovery_code = recovery_code
    return result


@app.post("/api/players/login", response_model=schemas.PlayerOut)
def login(payload: schemas.LoginIn, db: Session = Depends(get_db)):
    player = find_player_by_identifier(db, payload.identifier)
    if not player or not verify_password(payload.password, player.password_hash):
        raise HTTPException(status_code=401, detail="Email atau password salah.")
    ensure_not_blocked(player)
    return player


@app.post("/api/players/recover", response_model=schemas.RecoveryCodeOut)
def recover_password(
    payload: schemas.RecoverPasswordIn, db: Session = Depends(get_db)
):
    """Lupa password: verifikasi kode pemulihan, lalu ganti password."""
    generic_error = "Email/username atau kode pemulihan salah."
    player = find_player_by_identifier(db, payload.identifier)
    if not player or player.is_admin:
        raise HTTPException(status_code=400, detail=generic_error)
    if not player.recovery_code_hash:
        raise HTTPException(
            status_code=400,
            detail=(
                "Akun ini belum punya kode pemulihan. Minta admin reset password "
                "dari Admin Console, lalu buat kode baru di menu Akun."
            ),
        )
    if not verify_password(
        normalize_recovery_code(payload.recovery_code), player.recovery_code_hash
    ):
        raise HTTPException(status_code=400, detail=generic_error)

    ensure_not_blocked(player)
    player.password_hash = hash_password(payload.new_password)
    # Kode lama langsung tidak berlaku supaya tidak bisa dipakai ulang.
    new_code = generate_recovery_code()
    player.recovery_code_hash = hash_password(normalize_recovery_code(new_code))
    db.commit()
    return {
        "message": "Password berhasil diubah. Simpan kode pemulihan baru ini.",
        "recovery_code": new_code,
    }


@app.get("/api/players/{player_id}", response_model=schemas.PlayerOut)
def get_player(player_id: int, db: Session = Depends(get_db)):
    return get_player_or_404(db, player_id)


@app.post("/api/players/{player_id}/password", response_model=schemas.MessageOut)
def change_password(
    player_id: int, payload: schemas.ChangePasswordIn, db: Session = Depends(get_db)
):
    player = get_player_or_404(db, player_id)
    if not verify_password(payload.current_password, player.password_hash):
        raise HTTPException(status_code=400, detail="Password lama salah.")
    ensure_not_blocked(player)
    player.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password berhasil diganti."}


@app.post(
    "/api/players/{player_id}/recovery-code",
    response_model=schemas.RecoveryCodeOut,
)
def create_recovery_code(
    player_id: int, payload: schemas.RecoveryRequestIn, db: Session = Depends(get_db)
):
    """Buat kode pemulihan baru. Butuh password saat ini sebagai konfirmasi."""
    player = get_player_or_404(db, player_id)
    if not verify_password(payload.current_password, player.password_hash):
        raise HTTPException(status_code=400, detail="Password salah.")
    ensure_not_blocked(player)
    new_code = generate_recovery_code()
    player.recovery_code_hash = hash_password(normalize_recovery_code(new_code))
    db.commit()
    return {
        "message": "Kode pemulihan baru dibuat. Kode lama tidak berlaku.",
        "recovery_code": new_code,
    }


# ---------- ITEM & INVENTORY ----------

@app.get("/api/items", response_model=List[schemas.ItemOut])
def list_items(db: Session = Depends(get_db)):
    return db.query(models.Item).all()


@app.get("/api/players/{player_id}/inventory", response_model=List[schemas.InventoryOut])
def get_inventory(player_id: int, db: Session = Depends(get_db)):
    get_player_or_404(db, player_id)
    rows = (
        db.query(models.PlayerItem, models.Item)
        .join(models.Item, models.PlayerItem.item_code == models.Item.code)
        .filter(models.PlayerItem.player_id == player_id)
        .all()
    )
    return [
        schemas.InventoryOut(
            item_code=item.code, name=item.name, quantity=stock.quantity
        )
        for stock, item in rows
    ]


@app.post("/api/players/{player_id}/items/{item_code}/buy", response_model=schemas.MessageOut)
def buy_item(player_id: int, item_code: str, db: Session = Depends(get_db)):
    player = get_player_or_404(db, player_id)
    ensure_not_blocked(player)
    item = db.query(models.Item).filter_by(code=item_code).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item tidak ditemukan.")
    if player.coins < item.price:
        raise HTTPException(status_code=400, detail="Koin tidak cukup.")
    player.coins -= item.price
    stock = (
        db.query(models.PlayerItem)
        .filter_by(player_id=player_id, item_code=item_code)
        .first()
    )
    if stock:
        stock.quantity += 1
    else:
        db.add(
            models.PlayerItem(
                player_id=player_id, item_code=item_code, quantity=1
            )
        )
    db.commit()
    return {"message": f"Berhasil membeli {item.name}."}


# ---------- GAME SESSION ----------

@app.post("/api/games/start", response_model=schemas.SessionOut)
def start_game(payload: schemas.StartGameIn, db: Session = Depends(get_db)):
    player = get_player_or_404(db, payload.player_id)
    ensure_not_blocked(player)

    shield_active = False
    rapid_active = False
    for code in set(payload.equip):
        if code not in {"shield", "rapid"}:
            raise HTTPException(status_code=400, detail=f"Item {code} tidak dikenal.")
        stock = (
            db.query(models.PlayerItem)
            .filter_by(player_id=player.id, item_code=code)
            .first()
        )
        if not stock or stock.quantity < 1:
            raise HTTPException(status_code=400, detail=f"Item {code} tidak tersedia.")
        stock.quantity -= 1
        if code == "shield":
            shield_active = True
        if code == "rapid":
            rapid_active = True

    session = models.GameSession(
        player_id=player.id,
        seed=daily_seed(date.today().isoformat()),
        shield_active=shield_active,
        rapid_active=rapid_active,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@app.get("/api/games/{session_id}", response_model=schemas.SessionOut)
def get_session(session_id: int, db: Session = Depends(get_db)):
    session = (
        db.query(models.GameSession)
        .filter(models.GameSession.id == session_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Sesi tidak ditemukan.")
    return session


@app.post("/api/games/{session_id}/finish", response_model=schemas.FinishOut)
def finish_game(
    session_id: int, payload: schemas.FinishIn, db: Session = Depends(get_db)
):
    session = (
        db.query(models.GameSession)
        .filter(models.GameSession.id == session_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Sesi tidak ditemukan.")
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="Sesi sudah selesai.")

    player = get_player_or_404(db, session.player_id)
    valid, reason = validate_run(
        payload.score,
        payload.wave,
        payload.enemies_killed,
        payload.duration_seconds,
        payload.max_combo,
    )
    if player.is_blocked:
        valid, reason = False, "Akun telah diblokir admin."

    session.score = payload.score
    session.wave = payload.wave
    session.enemies_killed = payload.enemies_killed
    session.max_combo = payload.max_combo
    session.duration_seconds = payload.duration_seconds
    session.status = "finished"

    coins_earned = 0
    rank = None
    if valid:
        coins_earned = payload.score // 100 + payload.wave * 5 + payload.boss_kills * 20
        player.coins += coins_earned
        player.total_score += payload.score
        player.best_score = max(player.best_score, payload.score)

    db.add(
        models.Score(
            player_id=session.player_id,
            session_id=session.id,
            score=payload.score,
            wave=payload.wave,
            enemies_killed=payload.enemies_killed,
            max_combo=payload.max_combo,
            duration_seconds=payload.duration_seconds,
            validated=valid,
        )
    )
    db.commit()

    if valid:
        rank = (
            db.query(func.count(models.Score.id))
            .filter(models.Score.validated.is_(True), models.Score.score > payload.score)
            .scalar()
            + 1
        )

    return schemas.FinishOut(
        valid=valid,
        reason=reason,
        score=payload.score,
        rank=rank,
        coins_earned=coins_earned,
    )


# ---------- LEADERBOARD & HISTORY ----------

@app.get("/api/leaderboard", response_model=List[schemas.LeaderboardEntry])
def leaderboard(limit: int = Query(100, ge=1, le=100), db: Session = Depends(get_db)):
    # Ambil skor valid terbaik per pemain (1 akun = 1 entri) agar nama tidak dobel.
    rows = (
        db.query(models.Score, models.Player)
        .join(models.Player, models.Score.player_id == models.Player.id)
        .filter(
            models.Score.validated.is_(True),
            models.Player.is_blocked.is_(False),
        )
        .order_by(desc(models.Score.score), desc(models.Score.wave), desc(models.Score.enemies_killed), models.Score.created_at)
        .all()
    )
    best = []
    seen = set()
    for entry, player in rows:
        if player.id in seen:
            continue
        seen.add(player.id)
        best.append((entry, player))
        if len(best) >= limit:
            break
    return [
        schemas.LeaderboardEntry(
            rank=index + 1,
            player_id=player.id,
            username=player.username,
            display_name=player.display_name,
            score=entry.score,
            wave=entry.wave,
            enemies_killed=entry.enemies_killed,
            created_at=entry.created_at,
        )
        for index, (entry, player) in enumerate(best)
    ]


@app.get("/api/players/{player_id}/history", response_model=List[schemas.HistoryEntry])
def history(player_id: int, db: Session = Depends(get_db)):
    get_player_or_404(db, player_id)
    return (
        db.query(models.Score)
        .filter(models.Score.player_id == player_id)
        .order_by(desc(models.Score.created_at))
        .all()
    )


# ---------- ADMIN (khusus satu akun, butuh token) ----------

@app.post("/api/admin/login", response_model=schemas.AdminLoginOut)
def admin_login(payload: schemas.AdminLoginIn, db: Session = Depends(get_db)):
    admin = db.query(models.Player).filter_by(username=payload.username).first()
    if (
        not admin
        or not admin.is_admin
        or not verify_password(payload.password, admin.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Kredensial admin salah.")
    ensure_admin_coins(admin, db)
    return {"token": make_admin_token(admin.id), "admin": admin}


@app.get("/api/admin/stats", response_model=schemas.AdminStatsOut)
def admin_stats(
    admin: models.Player = Depends(require_admin), db: Session = Depends(get_db)
):
    scores = db.query(models.Score)
    return schemas.AdminStatsOut(
        players=db.query(func.count(models.Player.id)).scalar() or 0,
        blocked_players=db.query(func.count(models.Player.id))
        .filter(models.Player.is_blocked.is_(True))
        .scalar()
        or 0,
        finished_runs=scores.count(),
        valid_runs=scores.filter(models.Score.validated.is_(True)).count(),
        total_score=db.query(func.coalesce(func.sum(models.Score.score), 0))
        .filter(models.Score.validated.is_(True))
        .scalar()
        or 0,
        coins_in_circulation=db.query(func.coalesce(func.sum(models.Player.coins), 0)).scalar()
        or 0,
    )


@app.get("/api/admin/players", response_model=List[schemas.AdminPlayerOut])
def admin_players(
    admin: models.Player = Depends(require_admin), db: Session = Depends(get_db)
):
    return (
        db.query(models.Player)
        .order_by(desc(models.Player.best_score), models.Player.id)
        .all()
    )


@app.patch("/api/admin/players/{player_id}/block", response_model=schemas.MessageOut)
def set_player_blocked(
    player_id: int,
    payload: schemas.BlockIn,
    admin: models.Player = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = get_player_or_404(db, player_id)
    if target.is_admin:
        raise HTTPException(status_code=400, detail="Akun admin tidak bisa diblokir.")
    target.is_blocked = payload.blocked
    db.commit()
    action = "diblokir" if payload.blocked else "dibuka blokirannya"
    return {"message": f"{target.display_name} {action}."}


@app.post(
    "/api/admin/players/{player_id}/reset-password",
    response_model=schemas.AdminPasswordResetOut,
)
def admin_reset_password(
    player_id: int,
    admin: models.Player = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Reset password pemain yang lupa password dan tidak punya kode pemulihan."""
    target = get_player_or_404(db, player_id)
    if target.is_admin:
        raise HTTPException(status_code=400, detail="Akun admin tidak bisa direset dari sini.")

    temporary_password = generate_recovery_code()
    recovery_code = generate_recovery_code()
    target.password_hash = hash_password(temporary_password)
    target.recovery_code_hash = hash_password(normalize_recovery_code(recovery_code))
    db.commit()
    return {
        "message": f"Password {target.display_name} direset.",
        "temporary_password": temporary_password,
        "recovery_code": recovery_code,
    }


@app.get("/api/admin/scores", response_model=List[schemas.AdminScoreOut])
def admin_scores(
    admin: models.Player = Depends(require_admin), db: Session = Depends(get_db)
):
    rows = (
        db.query(models.Score, models.Player)
        .join(models.Player, models.Score.player_id == models.Player.id)
        .order_by(desc(models.Score.created_at))
        .limit(200)
        .all()
    )
    return [
        schemas.AdminScoreOut(
            id=entry.id,
            player_id=player.id,
            username=player.username,
            display_name=player.display_name,
            score=entry.score,
            wave=entry.wave,
            enemies_killed=entry.enemies_killed,
            max_combo=entry.max_combo,
            duration_seconds=entry.duration_seconds,
            validated=entry.validated,
            created_at=entry.created_at,
        )
        for entry, player in rows
    ]


@app.get("/api/admin/sessions", response_model=List[schemas.AdminSessionOut])
def admin_sessions(
    admin: models.Player = Depends(require_admin), db: Session = Depends(get_db)
):
    rows = (
        db.query(models.GameSession, models.Player)
        .join(models.Player, models.GameSession.player_id == models.Player.id)
        .order_by(desc(models.GameSession.created_at))
        .limit(200)
        .all()
    )
    return [
        schemas.AdminSessionOut(
            id=session.id,
            player_id=player.id,
            username=player.username,
            status=session.status,
            seed=session.seed,
            score=session.score,
            wave=session.wave,
            enemies_killed=session.enemies_killed,
            duration_seconds=session.duration_seconds,
            created_at=session.created_at,
        )
        for session, player in rows
    ]


@app.get("/health")
def health():
    return {"status": "ok", "game": "Space Fighter"}


# Dipakai frontend statis untuk membangunkan container gratis yang sedang tidur.
# SnapDeploy mengarahkan request pertama ke halaman wake, lalu memuat ulang URL ini.
# Setelah bangun, endpoint ini mengembalikan pengunjung ke halaman game.
_ALLOWED_WAKE_HOSTS = {
    "suntuk7574-create.github.io",
    "space-fighter-2a6cb.containers.snapdeploy.app",
    "localhost",
    "127.0.0.1",
}
_DEFAULT_WAKE_RETURN = "https://suntuk7574-create.github.io/space-fighter/"


@app.get("/wake")
def wake(return_to: str = Query(_DEFAULT_WAKE_RETURN)):
    parsed = urlparse(return_to)
    if parsed.scheme == "https" and parsed.hostname in _ALLOWED_WAKE_HOSTS:
        return RedirectResponse(return_to, status_code=302)
    return RedirectResponse(_DEFAULT_WAKE_RETURN, status_code=302)


# Sajikan frontend dari satu URL yang sama dengan API.
# Mount ditaruh paling bawah supaya rute /api, /docs, dan /health tetap menang.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )
