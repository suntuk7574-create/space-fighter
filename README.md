# 🚀 Space Fighter: Orbit Defense

Game **shoot-'em-up 3D** berbasis browser untuk tugas full-stack: **FastAPI + SQLAlchemy + PostgreSQL + Three.js**. Pemain mengendalikan spaceship dan mempertahankan orbit dari gelombang **serangga alien**.

> **Link publik utama (langsung kebuka, tanpa laptop, tanpa kartu):**
> https://suntuk7574-create.github.io/space-fighter/
>
> Frontend statis di GitHub Pages + backend cloud gratis SnapDeploy/Neon di `https://space-fighter-2a6cb.containers.snapdeploy.app`. Halaman game langsung tampil, tidak ada layar "Waking up container". Kalau backend sedang tidur, koneksi API pertama bisa nunggu ±1 menit lalu otomatis tersambung; balasan gateway **502/503/504** saat container bangun juga diulang otomatis, dan pill status server bisa diklik untuk memicu bangun manual. Cek backend: `/health` → `{"status":"ok","game":"Space Fighter"}`. Akun, koin, skor, leaderboard, dan admin tetap memakai backend yang sama, jadi tidak ada data yang berubah.
>
> **Link lama (masih cloud):** https://space-fighter-2a6cb.containers.snapdeploy.app — satu origin, tapi container tidur ±1 menit saat dibuka setelah sepi. Detail: `PANDUAN-SNAPDEPLOY.md`.
>
> **Link cadangan dari laptop:** https://suntuk-space-fighter-2.loca.lt — nyalakan ulang dengan `.\scripts\start-fixed-link.ps1` (tanpa akun, tanpa kartu). Detail + cara mengatasi halaman "Tunnel website ahead": `PANDUAN-LINK-MENETAP.md`.
>
> **Pasang di HP (PWA):** buka link di Chrome → menu ⋮ → **Add to Home Screen / Install app**. Ikon dan layar fullscreen sudah disiapkan (`manifest.json`, `sw.js`, `frontend/icons/`). Cara lengkap ada di `PANDUAN-LINK-MENETAP.md` bagian "Pasang di HP".
>
> Link lama Cloudflare (`trycloudflare.com`) sudah tidak dipakai. Alternatif ngrok ada di `scripts/start-fixed-link-ngrok.ps1`; opsi Render ada di `DEPLOY.md` + `render.yaml` (kartu hanya verifikasi, tapi bisa dilewati dengan SnapDeploy).
>
> **Butuh internet?** Link publik di atas butuh internet. Kalau backend + PostgreSQL jalan di laptop sendiri, game bisa dibuka lewat `http://127.0.0.1:8000` tanpa internet (mode lokal). Akun/skor tetap tersimpan di DB lokal.
>
> **Kapasitas:** render 3D ada di browser masing-masing, server cuma menangani login/sesi/skor. Demo laptop ini nyaman untuk **±30–50 pemain aktif bersamaan** (bisa lebih kalau sebagian cuma melihat leaderboard). Tidak ada batas hard-code. Untuk link stabil 24/7 + skala ratusan pemain, ikuti `DEPLOY.md`.

## ✨ Fitur

- Arena luar angkasa 3D: angkasa kosong berbintang, debu kosmik, dan batu asteroid yang melintang lewat (bukan grid datar).
- **Mekanik bensin ⛽ terbatas**: bensin maksimal 100%, terkuras selama terbang dan lebih boros saat menembak. Setiap kecoa/alien yang dikalahkan langsung menambah bensin (**+10**, boss **+30**), dan kadang menjatuhkan tabung ⛽ **+30**. Kalau bensin habis, pesawat kehilangan 1 nyawa dan hanya tersisa 20% bensin darurat.
- 6 spaceship futuristik dengan animasi 3D & **glow neon warna khas tiap pesawat**: **Vanguard** (biru), **Raptor** (oranye), **Phantom** (ungu), plus premium **SPECTRE** (mini & paling lincah, mint), **NOVA** (sayap sweep + inti emas), dan **TITAN** (kapaltempur besar, 4 mesin, hijau). Bilah sayap tajam, **meriam + kilat moncong di ujung sayap kiri/kanan**, lampu navigasi berkedip, api mesin, aura energi, dan jejak plasma makin terang saat pesawat bergerak. Senjata satu laras menyala bergantian kiri/kanan; Twin Blaster menyala dari dua sayap sekaligus; Nova Scatter menyebar dari kedua sisi. Premium dibeli di Shop dengan koin.
- 5 senjata dengan perilaku berbeda, semuanya kini berupa **bola api** (inti putih + ekor oranye + halo): **Pulse Cannon**, **Twin Blaster**, **Ion Lance** (tembus 3 musuh), **Nova Scatter** (5 bola api), **Plasma Core** (damage 2). Pesawat premium membuat bola api lebih besar dan lebih sakit: **SPECTRE ×1.4**, **NOVA ×1.7**, **TITAN ×2**.
- Musuh serangga alien: **Scarab**, **Semut**, **Tawon**, **Mantis**, **Stag**, dan **Rhino Beetle** (boss tiap wave ke-5).
- **Power-up jatuh dari alien**: 💚 Repair (+1 nyawa, maks 6), ⚡ Rapid Fire (cooldown ×0.55 selama 6 detik), 🛡️ Shield (menyerap 1–2 serangan), 🔥 Surge (bola api ×1.5 + lebih besar selama 6 detik), ⛽ Bensin +30, dan 🪙 Bonus skor +200. Status aktif tampil di HUD.
- **Batu meteor seragam & berbahaya**: semua batu di arena memakai bentuk yang sama, **selalu bergerak** melintasi layar, dan **bisa menabrak pesawat**. Saat kena, muncul **efek kaca kokpit pecah** + suara pecahan, nyawa berkurang, dan layar bergetar. Meteor juga bisa ditembak hancur (+50 skor) dan kadang menjatuhkan bensin.
- **Suara game sintetis** pakai Web Audio API (tembakan, ledakan, pickup, damage, shield, fanfare sektor, musik ambien). Tanpa file audio eksternal; bisa dibisu lewat tombol 🔊 atau tombol `M`.
- **Menu loadout lebih rapi**: preview pesawat + stat (kecepatan, damage, fire rate, agilitas, DPS), tag stat di tiap kartu pesawat/senjata, dan daftar item yang dipakai.
- **Seed harian** deterministik (SHA-256 + LCG) sehingga pola spawn sama untuk semua pemain.
- Akun, koin, inventory, item, riwayat sesi, dan **leaderboard global** tersimpan di database relasional.
- **Login pakai email + password** (email unik, username dibuat otomatis). Sesi tersimpan di browser → **auto-login**, tidak perlu login lagi saat membuka ulang link di perangkat yang sama.
- **Lupa password tanpa email**: setiap akun baru mendapat **kode pemulihan** `SF-XXXX-XXXX` yang ditampilkan sekali (backend hanya menyimpan hash-nya). Buka **🔑 Lupa password?** → isi email/username + kode + password baru. Pemain yang sudah login bisa ganti password atau membuat kode baru lewat menu **Akun Pilot** (klik nama di kanan atas). Admin juga bisa **Reset pass** dari konsol kalau kode hilang.
- Radar/mini-map sektor, efek partikel, glow, dan **kontrol gesture murni di HP (tanpa tombol)**: tempel + geser jari ke mana saja → pesawat bebas mengikuti ke atas/bawah/kiri/kanan dan **tembak otomatis** selama jari menempel; lepas jari = berhenti. Keyboard tetap ada untuk desktop (A/D/←/→ + W/S/↑/↓ + SPACE).
- **Tampilan lebih epik & arcade**: vignette sinematik + scanline halus, cahaya pinggir yang berdenyut (desktop), kilat layar saat kena damage, angka skor/damage melayang, `COMBO!` besar tiap 5 kill, HUD skor berdenyut, dan pop sektor tiap wave. Semua efek ringan: teks dibatasi maksimal 16 dan tetap dipangkas di mode hemat daya.
- **Mode hemat daya otomatis di HP** (terdeteksi lewat layar sentuh, bukan cuma lebar layar): render 30 FPS, resolusi turun ke 0.85×, antialias mati, radar digambar 10×/detik tanpa blur, bintang/debu/asteroid/partikel/jejak plasma dipangkas, dan api mesin disederhanakan. Kualitas penuh tetap dipakai di desktop. Untuk uji coba, tambahkan `?low=1` di URL.
- Halaman login/daftar bergaya landing page (orbit animasi, tab Login/Daftar) dan HUD game yang dipoles.
- **Admin console khusus satu akun**: tombol/admin login **disembunyikan dari pemain biasa**. Pemilik membuka pintu masuk lewat parameter portal pribadi sekali, lalu token HMAC 24 jam membuat tombol 🛡️ Admin muncul di perangkatnya saja.
- **Hak blokir admin**: dari tabel Pemain, admin bisa **Blokir / Buka blokir** akun. Pemain diblokir tidak bisa login, mulai sesi, beli item, atau masuk leaderboard; skor terakhirnya tetap ditolak. **Peringkat lawan tetap bisa dilihat semua pemain** lewat Leaderboard.

## 🛡️ Akses admin (khusus pemilik game)

Buka URL game dengan parameter portal pribadi (disimpan pemilik sebagai bookmark, **jangan dibagikan**) → tombol **🛡️ Masuk sebagai Admin** akan muncul → masukkan kredensial admin dari environment variable berikut:

```env
ADMIN_USERNAME=admin
ADMIN_PASSWORD=password-baru-anda
ADMIN_DISPLAY_NAME=Administrator
ADMIN_SECRET=string-acak-panjang
```

Hanya satu akun yang bisa menjadi admin; endpoint admin menolak request tanpa `X-Admin-Token` yang valid. Tombol admin otomatis hilang untuk pemain biasa.

## 🛠️ Teknologi

| Lapisan | Teknologi |
|---|---|
| Backend | Python 3.15, FastAPI, SQLAlchemy ORM, Pydantic, PBKDF2 |
| Database | PostgreSQL (opsi MySQL/MariaDB didukung via URL SQLAlchemy) |
| Frontend | HTML5, CSS, JavaScript, Three.js (disimpan lokal di `frontend/vendor/`) |
| Testing | pytest |
| Deploy | GitHub Pages (frontend statis) + SnapDeploy + Neon (backend), atau Cloudflare quick tunnel untuk demo |

## 📁 Struktur

```
space-fighter/
├── backend/
│   ├── app/          # main.py, models.py, schemas.py, game_logic.py, security.py
│   ├── tests/        # unit test game_logic
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html    # game 3D + integrasi REST
│   ├── index-2d.html # cadangan versi 2D
│   └── vendor/       # three.min.js (lokal, tanpa CDN)
├── scripts/
│   ├── start-demo.ps1    # PostgreSQL + backend + tunnel publik
│   └── setup-remote.ps1  # bantuan push GitHub
├── DOKUMENTASI.md    # ERD, algoritma, API, pembagian peran, AI agent
├── INSTALL.md        # instalasi lokal
└── DEPLOY.md         # deploy permanen Render + Neon
```

## ▶️ Menjalankan lokal

```powershell
# 1. siapkan database (lihat INSTALL.md), lalu:
cd backend
python -m pip install -r requirements.txt
copy .env.example .env   # isi DATABASE_URL
python -m uvicorn app.main:app --reload

# 2. buka http://127.0.0.1:8000
```

API docs otomatis: `http://127.0.0.1:8000/docs`

Jalankan tes:

```powershell
cd backend
python -m pytest -q
```

## 🌐 Deploy permanen

Link utama memakai **GitHub Pages** untuk frontend statis. Setiap push ke `main` otomatis di-deploy oleh `.github/workflows/deploy-pages.yml`. Backend tetap berjalan di **SnapDeploy + Neon**; alamatnya ditentukan oleh `CLOUD_API` di `frontend/index.html`, jadi frontend bisa dipindah ke host statis mana pun tanpa mengubah data pemain.

Panduan backend/database ada di **`PANDUAN-SNAPDEPLOY.md`**; opsi Render ada di **`DEPLOY.md`**.

## 📚 Dokumentasi

- [`DOKUMENTASI.md`](DOKUMENTASI.md) — dokumentasi tugas lengkap
- [`INSTALL.md`](INSTALL.md) — panduan instalasi
- [`DEPLOY.md`](DEPLOY.md) — panduan deploy

Dibuat dengan bantuan AI Coding Agent **OpenCode**. Seluruh aset visual dibuat prosedural dari geometri Three.js; tidak ada aset berhak cipta yang disalin.
