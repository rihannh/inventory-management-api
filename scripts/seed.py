"""
Seed script — mengisi database dengan dummy data awal.

Jalankan dengan:
    python scripts/seed.py

Data yang dibuat:
- 3 Divisi
- 4 Akun pengguna (1 admin, 1 pengadaan, 2 ruangan)
- 10 Item barang inventaris
"""

import sys
import os

# Pastikan root project ada di sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.orm import Session

from app.db.database import _get_engine, _get_session_factory
from app.core.security import hash_password
from app.models.division import Division
from app.models.user import User, UserRole
from app.models.item import Item
import app.models  # noqa: F401 — register semua model ke metadata


# ---------------------------------------------------------------------------
# Data dummy
# ---------------------------------------------------------------------------

DIVISIONS = [
    "Divisi Administrasi",
    "Divisi Teknologi Informasi",
    "Divisi Keuangan",
]

USERS = [
    {
        "name": "Admin Pusat",
        "username": "admin",
        "password": "0",
        "role": UserRole.ADMIN_CENTRAL,
        "division": None,
    },
    {
        "name": "Tim Pengadaan",
        "username": "pengadaan",
        "password": "pengadaan123",
        "role": UserRole.PENGADAAN,
        "division": "Divisi Administrasi",
    },
    {
        "name": "Ruangan TI",
        "username": "ruangan_ti",
        "password": "ruangan123",
        "role": UserRole.RUANGAN,
        "division": "Divisi Teknologi Informasi",
    },
    {
        "name": "Ruangan Keuangan",
        "username": "ruangan_keu",
        "password": "ruangan123",
        "role": UserRole.RUANGAN,
        "division": "Divisi Keuangan",
    },
]

ITEMS = [
    {"name": "Kertas A4 80gsm", "unit": "rim", "stock": 100},
    {"name": "Pulpen Ballpoint", "unit": "pcs", "stock": 200},
    {"name": "Tinta Printer Hitam", "unit": "botol", "stock": 30},
    {"name": "Tinta Printer Warna", "unit": "botol", "stock": 20},
    {"name": "Staples No. 10", "unit": "kotak", "stock": 50},
    {"name": "Map Plastik", "unit": "pcs", "stock": 150},
    {"name": "Buku Tulis A5", "unit": "pcs", "stock": 80},
    {"name": "Spidol Whiteboard", "unit": "pcs", "stock": 40},
    {"name": "Penghapus Papan Tulis", "unit": "pcs", "stock": 15},
    {"name": "Flashdisk 32GB", "unit": "pcs", "stock": 10},
]


# ---------------------------------------------------------------------------
# Seeder
# ---------------------------------------------------------------------------

def seed(db: Session) -> None:
    print("=" * 50)
    print("  Inventory Management System — Seeder")
    print("=" * 50)

    # --- Divisions ---
    print("\n[1/3] Membuat divisi...")
    division_map: dict[str, Division] = {}
    for div_name in DIVISIONS:
        existing = db.query(Division).filter(Division.name == div_name).first()
        if existing:
            print(f"  ⚠  Divisi '{div_name}' sudah ada, dilewati.")
            division_map[div_name] = existing
        else:
            div = Division(name=div_name)
            db.add(div)
            db.flush()  # dapatkan id sebelum commit
            division_map[div_name] = div
            print(f"  ✓  Divisi '{div_name}' dibuat.")
    db.commit()

    # --- Users ---
    print("\n[2/3] Membuat akun pengguna...")
    for u in USERS:
        existing = db.query(User).filter(User.username == u["username"]).first()
        if existing:
            print(f"  ⚠  User '{u['username']}' sudah ada, dilewati.")
            continue

        division_id = None
        if u["division"]:
            div = division_map.get(u["division"])
            if div:
                division_id = div.id

        user = User(
            name=u["name"],
            username=u["username"],
            password_hash=hash_password(u["password"]),
            role=u["role"],
            division_id=division_id,
            is_active=True,
        )
        db.add(user)
        print(f"  ✓  User '{u['username']}' ({u['role'].value}) dibuat.")
    db.commit()

    # --- Items ---
    print("\n[3/3] Membuat data barang...")
    for item_data in ITEMS:
        existing = db.query(Item).filter(Item.name == item_data["name"]).first()
        if existing:
            print(f"  ⚠  Item '{item_data['name']}' sudah ada, dilewati.")
            continue

        item = Item(
            name=item_data["name"],
            unit=item_data["unit"],
            stock=item_data["stock"],
        )
        db.add(item)
        print(f"  ✓  Item '{item_data['name']}' ({item_data['stock']} {item_data['unit']}) dibuat.")
    db.commit()

    # --- Summary ---
    print("\n" + "=" * 50)
    print("  Seeding selesai!")
    print("=" * 50)
    print("\nAkun yang tersedia:")
    print(f"  {'Username':<20} {'Password':<20} {'Role'}")
    print(f"  {'-'*20} {'-'*20} {'-'*20}")
    for u in USERS:
        print(f"  {u['username']:<20} {u['password']:<20} {u['role'].value}")
    print()


if __name__ == "__main__":
    engine = _get_engine()
    SessionLocal = _get_session_factory()
    db: Session = SessionLocal()
    try:
        seed(db)
    except Exception as e:
        db.rollback()
        print(f"\n❌ Error: {e}")
        raise
    finally:
        db.close()
