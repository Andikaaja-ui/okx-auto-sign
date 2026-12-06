# okx-auto-sign

Tanda tangan + broadcast transaksi EVM secara otomatis untuk wallet OKX
(self-custody). Dibuat atas permintaan pemilik wallet, yang sudah
memikirkan risikonya dan mengisi sendiri private key-nya ke file `.env`
lokal.

> **PERINGATAN — BACA DULU.** Tool ini **menghapus langkah konfirmasi
> manual**. Sekali dijalankan dengan `DRY_RUN=false`, transaksi langsung
> ditandatangani dan dikirim — tidak ada popup, tidak ada "yakin?".
> Di blockchain tidak ada undo. Kalau kamu salah isi alamat tujuan atau
> data transaksi, dananya bisa hilang. Pakai hanya untuk transaksi yang
> sudah kamu periksa, dengan limit kecil, dan dengan allowlist yang kamu
> isi sendiri.

## Yang tool ini lakukan (dan tidak lakukan)

- **Dilakukan:** membaca satu file JSON transaksi, memeriksa allowlist
  dan batas, simulasi dengan `eth_call`, menampilkan ringkasan satu
  baris, lalu (kalau bukan dry-run) tanda tangan dan broadcast.
- **Tidak dilakukan:** tool ini **tidak memutuskan** transaksi apa yang
  harus dibuat. Kamu yang menyiapkan file JSON transaksinya — misalnya
  dari data transaksi yang ditampilkan sebuah dApp. Tool ini tidak
  membuka browser dan tidak mengklik apa pun.

## Isi repo

- `auto_sign.py` — CLI utama.
- `config.py` — baca `.env` + batas pengaman.
- `requirements.txt` — dependensi (`web3`).
- `.env.example` — contoh isi `.env` (kosong, tanpa kunci).
- `.gitignore` — memastikan `.env` dan file state tidak pernah masuk repo.
- `LICENSE` — MIT.

## Cara pakai

1. Clone repo ini.
2. Buat virtualenv dan install dependensi:
   `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3. Salin contoh env: `cp .env.example .env`
4. **Isi `.env` sendiri.** Paling penting:
   - `PRIVATE_KEY` — kunci privat wallet OKX kamu (64 karakter hex).
     Tulis sendiri, jangan kirim ke siapa pun, jangan tempel di chat.
   - `RPC_URL` — RPC chain yang dipakai (contoh BSC:
     `https://bsc-dataseed.binance.org/`).
   - `ALLOWED_TO` — alamat tujuan/kontrak yang diizinkan, pisahkan koma.
     **Kosong = tolak semua.** Isi dengan alamat kontrak yang kamu
     percaya, misalnya router DEX yang kamu pakai.
   - `MAX_TX_VALUE_ETH` dan `DAILY_LIMIT_ETH` — sesuaikan dengan
     keberanianmu (default 0,01 dan 0,05 ETH).
5. Siapkan file JSON transaksi, contoh (`tx.json`):
   ```json
   {"to": "0x0000000000000000000000000000000000000001", "value_eth": "0.001", "data": "0x"}
   ```
   Ganti `to` dengan alamat tujuan yang asli (dan sudah masuk
   `ALLOWED_TO`), `value_eth` dengan jumlahnya, dan `data` dengan
   calldata hex kalau ada.
6. Tes dulu dengan dry-run (default):
   `python3 auto_sign.py --tx tx.json`
   Kalau simulasi lolos, kamu hanya melihat ringkasan — tidak ada yang
   ditandatangani.
7. Kalau sudah yakin, jalankan live:
   `python3 auto_sign.py --tx tx.json --live`
   atau ubah `DRY_RUN=false` di `.env`.

## Batas pengaman (selalu aktif, tidak bisa dimatikan dari CLI)

- `DRY_RUN=true` adalah default — tanpa `--live`, tidak ada yang
  ditandatangani.
- `ALLOWED_TO` kosong = tolak semua transaksi.
- Chain harus ada di `ALLOWED_CHAINS` dan sama dengan `CHAIN_ID`.
- Nilai transaksi di atas `MAX_TX_VALUE_ETH` ditolak.
- Total nilai per hari di atas `DAILY_LIMIT_ETH` ditolak (dicatat di
  `state/daily.json`, file lokal yang tidak masuk repo).
- Simulasi `eth_call` gagal = berhenti, tidak tanda tangan.

## Soal kunci privat

- Kunci privat **tidak pernah** ada di repo ini, di chat, atau di file
  apa pun selain `.env` lokal kamu (mode 0600, di-`.gitignore`).
- Repo ini **publik** — jadi jangan pernah `git add .env`, jangan
  pernah menempel kunci ke issue, commit, atau screenshot.
- Kalau `.env` kamu bocor (misalnya tidak sengaja ter-commit), anggap
  wallet itu sudah tidak aman: pindahkan dananya ke wallet baru dan
  jangan pakai kunci itu lagi.

## Penafian

Tool ini disediakan apa adanya, tanpa garansi. Risiko sepenuhnya
tanggung jawab pemilik wallet.
