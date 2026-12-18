"""Tes pesawat JUGGERNAUT, koin boss, dan koin unlimited admin."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main, models, schemas
from app.database import Base
from app.security import hash_password

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _setup():
    Base.metadata.create_all(bind=engine)
    db = TestingSession()
    db.query(models.PlayerItem).delete()
    db.query(models.Score).delete()
    db.query(models.GameSession).delete()
    db.query(models.Player).delete()
    db.query(models.Item).delete()
    db.commit()
    return db


def test_seed_juggernaut_harga_2000():
    item = next(i for i in main.SEED_ITEMS if i["code"] == "ship_juggernaut")
    assert item["price"] == 2000
    assert "10 peluru" in item["description"]
    assert "×4" in item["description"]


def test_admin_beli_dengan_1_miliyar_koin():
    db = _setup()
    try:
        admin = models.Player(
            username="admin-uji",
            display_name="Admin Uji",
            password_hash=hash_password("admin123"),
            coins=1_000_000_000,
            is_admin=True,
        )
        db.add(admin)
        db.add(models.Item(code="ship_juggernaut", name="JUGGERNAUT", description="", price=2000))
        db.commit()
        db.refresh(admin)

        res = main.buy_item(admin.id, "ship_juggernaut", db)
        assert "Berhasil membeli" in res["message"]
        assert admin.coins == 999_998_000
        assert db.query(models.PlayerItem).filter_by(player_id=admin.id).count() == 1
    finally:
        db.close()


def test_admin_login_mendapat_1_miliyar_koin():
    db = _setup()
    try:
        admin = models.Player(
            username="admin-uji",
            display_name="Admin Uji",
            password_hash=hash_password("admin123"),
            coins=10,
            is_admin=True,
        )
        db.add(admin)
        db.commit()

        res = main.admin_login(
            schemas.AdminLoginIn(username="admin-uji", password="admin123"), db
        )
        assert res["admin"].coins >= 1_000_000_000
        db.refresh(admin)
        assert admin.coins >= 1_000_000_000
    finally:
        db.close()


def test_boss_memberi_20_koin_di_akhir_run():
    db = _setup()
    try:
        player = models.Player(
            username="pilot-uji",
            display_name="Pilot Uji",
            password_hash=hash_password("password123"),
            coins=0,
        )
        db.add(player)
        db.commit()
        db.refresh(player)

        session = main.start_game(
            schemas.StartGameIn(player_id=player.id, equip=[]), db
        )
        res = main.finish_game(
            session.session_id,
            schemas.FinishIn(
                score=1000,
                wave=5,
                enemies_killed=20,
                max_combo=5,
                duration_seconds=120,
                boss_kills=2,
            ),
            db,
        )
        assert res.valid is True
        # 1000/100 + 5*5 + 2*20 = 75
        assert res.coins_earned == 75
        db.refresh(player)
        assert player.coins == 75
    finally:
        db.close()
