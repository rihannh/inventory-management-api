# Sistem Informasi Manajemen Inventaris Barang

Backend RESTful API untuk mengelola inventaris barang secara real-time, transparan, dan anti-manipulasi. Sistem ini mendukung alur pengajuan permintaan barang, proses approval bertingkat, dan validasi pengambilan barang menggunakan PIN 4-digit.

---

## Tech Stack

- **FastAPI** — framework web Python yang cepat dan modern
- **SQLAlchemy** — ORM untuk interaksi dengan database
- **PostgreSQL** — database relasional utama
- **Alembic** — manajemen migrasi database
- **JWT (python-jose)** — autentikasi stateless berbasis token
- **bcrypt (passlib)** — hashing password yang aman
- **Pydantic** — validasi data dan serialisasi schema
- **uvicorn** — ASGI server untuk menjalankan aplikasi

---

## Prasyarat

Pastikan perangkat Anda sudah terinstal:

- **Python 3.11+**
- **PostgreSQL** (versi 13 ke atas)
- `pip` dan `venv`

---

## Instalasi

### 1. Clone repository

```bash
git clone <url-repository>
cd remake_inventory_backend
```

### 2. Buat dan aktifkan virtual environment

```bash
python -m venv .venv
```

Aktifkan virtual environment:

- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
- **Windows (CMD):**
  ```cmd
  .venv\Scripts\activate.bat
  ```
- **Linux / macOS:**
  ```bash
  source .venv/bin/activate
  ```

### 3. Install dependency

```bash
pip install -r requirements.txt
```

---

## Konfigurasi Environment

Salin file contoh environment dan sesuaikan nilainya:

```bash
cp .env.example .env
```

Edit file `.env` dengan konfigurasi Anda:

```env
DATABASE_URL=postgresql://user:password@localhost:5432/inventory_db
SECRET_KEY=your-very-secret-key-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
ALLOWED_ORIGINS=["http://localhost:3000"]
BCRYPT_ROUNDS=12
```

| Variabel                    | Keterangan                                              |
|-----------------------------|----------------------------------------------------------|
| `DATABASE_URL`              | Koneksi string ke database PostgreSQL                   |
| `SECRET_KEY`                | Secret key untuk signing JWT (ganti di production)      |
| `ALGORITHM`                 | Algoritma JWT, default `HS256`                          |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Durasi token JWT dalam menit, default `60`            |
| `ALLOWED_ORIGINS`           | Daftar origin yang diizinkan untuk CORS (JSON array)    |
| `BCRYPT_ROUNDS`             | Cost factor bcrypt, default `12`                        |

---

## Migrasi Database

Pastikan database PostgreSQL sudah berjalan dan `DATABASE_URL` sudah dikonfigurasi dengan benar, lalu jalankan migrasi:

```bash
alembic upgrade head
```

Untuk membuat migrasi baru setelah mengubah model:

```bash
alembic revision --autogenerate -m "deskripsi perubahan"
alembic upgrade head
```

---

## Menjalankan Server Development

```bash
uvicorn app.main:app --reload
```

Server akan berjalan di `http://localhost:8000`.

Flag `--reload` mengaktifkan hot-reload sehingga server otomatis restart saat ada perubahan kode.

---

## Menjalankan Test Suite

```bash
pytest tests/ -v
```

Untuk menjalankan subset test tertentu:

```bash
# Hanya unit tests
pytest tests/unit/ -v

# Hanya integration tests
pytest tests/integration/ -v

# Test spesifik berdasarkan nama
pytest tests/ -v -k "test_login"
```

---

## Dokumentasi API

Setelah server berjalan, dokumentasi interaktif tersedia di:

- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

---

## Deskripsi Role

Sistem menggunakan tiga role dengan hak akses yang berbeda:

### Admin Central (`admin_central`)

Bertanggung jawab atas manajemen akun dan master data sistem.

- Membuat, mengubah, dan menonaktifkan akun pengguna (`/users`)
- Mengelola data divisi/ruangan (`/divisions`)
- Membaca seluruh audit log aktivitas sistem (`/audit-logs`)

### Pengadaan (`pengadaan`)

Bertanggung jawab atas pengelolaan stok dan proses approval permintaan.

- Mengelola data master barang (`/items`) — tambah, ubah, hapus, koreksi stok
- Mencatat stok barang masuk beserta bukti penerimaan (`/stock-movements/in`)
- Melihat riwayat seluruh mutasi barang (`/stock-movements`)
- Memproses permintaan barang dari Ruangan — ubah status ke PENDING, APPROVED, atau REJECTED (`/requests/{id}/status`)
- Menyelesaikan penyerahan barang dengan konfirmasi PIN dari Ruangan (`/requests/{id}/complete`)
- Mengakses laporan barang masuk, keluar, dan permintaan (`/reports`)

### Ruangan (`ruangan`)

Mewakili unit/divisi yang membutuhkan barang.

- Mengajukan permintaan barang (barang yang sudah ada atau usulan barang baru) (`/requests`)
- Melihat daftar dan detail permintaan milik sendiri (`/requests/my`)
- Melihat katalog barang beserta stok tersedia (`/items`)

---

## Alur Bisnis Utama

### Siklus Hidup Permintaan Barang

```
[Ruangan] POST /requests
    → status: REQUESTED

[Pengadaan] PATCH /requests/{id}/status  { "status": "PENDING" }
    → status: PENDING

[Pengadaan] PATCH /requests/{id}/status  { "status": "APPROVED" }
    → status: APPROVED
    → PIN 4-digit di-generate dan dikembalikan ke Pengadaan
    → Pengadaan menyerahkan PIN ke Ruangan secara fisik saat penyerahan barang

[Pengadaan] POST /requests/{id}/complete  { "pin_code": "XXXX" }
    → Pengadaan memasukkan PIN yang dikonfirmasi dari Ruangan
    → status: COMPLETED
    → stok barang berkurang otomatis
    → mutasi stok OUT tercatat
```

Diagram transisi status:

```
REQUESTED → PENDING → APPROVED → COMPLETED
REQUESTED → APPROVED → COMPLETED
REQUESTED → REJECTED  (terminal)
PENDING   → REJECTED  (terminal)
```

Status `COMPLETED` dan `REJECTED` adalah status terminal — tidak dapat diubah lagi.

### Mekanisme PIN (Anti-Manipulasi)

PIN 4-digit di-generate secara kriptografis saat permintaan disetujui. PIN hanya dikembalikan sekali kepada Pengadaan pada saat approval. Pengadaan menyerahkan PIN ke Ruangan secara fisik. Saat penyelesaian, Pengadaan memasukkan PIN yang dikonfirmasi dari Ruangan — memastikan penyerahan barang tidak bisa diselesaikan tanpa kehadiran Ruangan.

### Kalkulasi Stok Tersedia

Stok tersedia dihitung secara real-time setiap kali endpoint GET `/items` dipanggil:

```
stok_tersedia = stok_fisik - SUM(quantity dari requests WHERE status='APPROVED' AND item_id=X)
```

Ini mencegah over-commitment stok untuk permintaan yang sudah disetujui tapi belum diselesaikan.

---

## Contoh Request API

### 1. Login

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "password": "password123"
  }'
```

Response:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

Simpan `access_token` untuk digunakan di header `Authorization` pada request berikutnya.

---

### 2. Buat Permintaan Barang (Ruangan)

```bash
curl -X POST http://localhost:8000/api/v1/requests \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token_ruangan>" \
  -d '{
    "item_id": 1,
    "quantity": 5,
    "reason": "Kebutuhan operasional ruang rapat lantai 3"
  }'
```

Untuk mengusulkan barang baru (item belum ada di katalog):

```bash
curl -X POST http://localhost:8000/api/v1/requests \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token_ruangan>" \
  -d '{
    "item_id": null,
    "requested_item_name": "Kursi Ergonomis",
    "quantity": 2,
    "reason": "Penggantian kursi rusak"
  }'
```

Response:

```json
{
  "id": 10,
  "user_id": 5,
  "item_id": 1,
  "requested_item_name": null,
  "quantity": 5,
  "reason": "Kebutuhan operasional ruang rapat lantai 3",
  "status": "REQUESTED",
  "created_at": "2025-01-15T08:30:00",
  "updated_at": "2025-01-15T08:30:00"
}
```

---

### 3. Approve Permintaan (Pengadaan)

```bash
curl -X PATCH http://localhost:8000/api/v1/requests/10/status \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token_pengadaan>" \
  -d '{
    "status": "APPROVED"
  }'
```

Response (PIN dikembalikan hanya pada saat approval):

```json
{
  "id": 10,
  "user_id": 5,
  "item_id": 1,
  "quantity": 5,
  "reason": "Kebutuhan operasional ruang rapat lantai 3",
  "status": "APPROVED",
  "pin_code": "7342",
  "created_at": "2025-01-15T08:30:00",
  "updated_at": "2025-01-15T09:00:00"
}
```

Pengadaan menyerahkan PIN `7342` ke Ruangan secara fisik saat penyerahan barang.

---

### 4. Selesaikan Permintaan dengan PIN (Pengadaan)

```bash
curl -X POST http://localhost:8000/api/v1/requests/10/complete \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token_pengadaan>" \
  -d '{
    "pin_code": "7342"
  }'
```

Response:

```json
{
  "id": 10,
  "user_id": 5,
  "item_id": 1,
  "quantity": 5,
  "reason": "Kebutuhan operasional ruang rapat lantai 3",
  "status": "COMPLETED",
  "created_at": "2025-01-15T08:30:00",
  "updated_at": "2025-01-15T09:15:00"
}
```

Stok barang berkurang otomatis sebesar 5 unit dan mutasi stok OUT tercatat.

---

### 5. Catat Stok Masuk (Pengadaan)

```bash
curl -X POST http://localhost:8000/api/v1/stock-movements/in \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token_pengadaan>" \
  -d '{
    "item_id": 1,
    "quantity": 50,
    "receipt_url": "https://storage.example.com/receipts/receipt-2025-001.pdf"
  }'
```

---

## Struktur Proyek

```
.
├── app/
│   ├── api/v1/endpoints/   # Route handlers (auth, users, items, requests, dll)
│   ├── core/               # Security, dependencies, exception handlers
│   ├── db/                 # Database engine dan session
│   ├── models/             # SQLAlchemy ORM models
│   ├── repositories/       # Data access layer
│   ├── schemas/            # Pydantic schemas (request/response)
│   ├── services/           # Business logic layer
│   ├── config.py           # Konfigurasi dari environment variables
│   └── main.py             # Entry point aplikasi
├── tests/
│   ├── unit/               # Unit tests (service layer, security)
│   └── integration/        # Integration tests (endpoint testing)
├── alembic.ini             # Konfigurasi Alembic
├── .env.example            # Contoh file environment
└── requirements.txt        # Dependency Python
```
