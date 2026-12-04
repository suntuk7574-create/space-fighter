"""Tes alur lupa password memakai SQLite in-memory (tanpa server/PostgreSQL)."""

import pytest
from fastapi import HTTPException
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


def test_alur_lupa_password_dan_reset_admin():
    Base.metadata.create_all(bind=engine)
    db = TestingSession()
    try:
        registered = main.register(
            schemas.PlayerCreate(
                email="pilot@example.com",
                display_name="Pilot Uji",
                password="password123",
            ),
            db,
        )
        player_id = registered.id
        first_code = registered.recovery_code
        assert first_code.startswith("SF-")

        stored = db.query(models.Player).filter_by(id=player_id).first()
        assert stored.recovery_code_hash
        assert first_code not in stored.recovery_code_hash

        admin = models.Player(
            username="admin-uji",
            display_name="Admin Uji",
            password_hash=hash_password("admin123"),
            is_admin=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

        # Kode salah tidak boleh mengubah password.
        with pytest.raises(HTTPException) as wrong:
            main.recover_password(
                schemas.RecoverPasswordIn(
                    identifier="pilot@example.com",
                    recovery_code="SF-AAAA-BBBB",
                    new_password="password-baru",
                ),
                db,
            )
        assert wrong.value.status_code == 400

        # Kode benar mengganti password dan merotasi kode.
        recovered = main.recover_password(
            schemas.RecoverPasswordIn(
                identifier="pilot@example.com",
                # Spasi/huruf kecil/tanpa prefix tetap diterima.
                recovery_code=first_code.lower().replace("sf-", ""),
                new_password="password-baru",
            ),
            db,
        )
        second_code = recovered["recovery_code"]
        assert second_code != first_code

        assert main.login(
            schemas.LoginIn(identifier="pilot@example.com", password="password-baru"),
            db,
        ).id == player_id

        # Ganti password saat sudah login.
        main.change_password(
            player_id,
            schemas.ChangePasswordIn(
                current_password="password-baru", new_password="password-ketiga"
            ),
            db,
        )
        assert main.login(
            schemas.LoginIn(identifier="pilot@example.com", password="password-ketiga"),
            db,
        ).id == player_id

        # Buat kode pemulihan baru (butuh password saat ini).
        made = main.create_recovery_code(
            player_id,
            schemas.RecoveryRequestIn(current_password="password-ketiga"),
            db,
        )
        third_code = made["recovery_code"]
        assert third_code != second_code

        # Reset oleh admin: password sementara + kode baru langsung aktif.
        reset_data = main.admin_reset_password(player_id, admin=admin, db=db)
        assert main.login(
            schemas.LoginIn(
                identifier="pilot@example.com",
                password=reset_data["temporary_password"],
            ),
            db,
        ).id == player_id
        main.recover_password(
            schemas.RecoverPasswordIn(
                identifier="pilot@example.com",
                recovery_code=reset_data["recovery_code"],
                new_password="password-final",
            ),
            db,
        )
        assert main.login(
            schemas.LoginIn(identifier="pilot@example.com", password="password-final"),
            db,
        ).id == player_id
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
