#!/usr/bin/env python3
"""okx-auto-sign — tanda tangan + broadcast transaksi EVM secara otomatis.

PERINGATAN: tool ini MENGHAPUS langkah konfirmasi manual. Sekali dijalankan
dengan DRY_RUN=false, transaksi langsung ditandatangani dan dikirim.
Pakai hanya untuk transaksi yang sudah kamu periksa, dengan limit kecil,
dan dengan allowlist alamat yang kamu isi sendiri.

Alur setiap transaksi:
  1. Periksa allowlist (alamat tujuan + chain) dan batas nilai/harian.
  2. Simulasi dengan eth_call — kalau simulasi gagal/revert, BERHENTI.
  3. Tampilkan ringkasan satu baris.
  4. Kalau DRY_RUN=true (default): berhenti di sini, tidak ada yang
     ditandatangani.
  5. Kalau DRY_RUN=false: tanda tangan dengan kunci dari .env dan broadcast.

Kunci privat TIDAK PERNAH ada di repo ini. File .env diisi sendiri oleh
pemilik wallet dan tidak pernah di-commit (lihat .gitignore).
"""

import argparse
import json
import os
import sys
from datetime import date

from web3 import Web3

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config

STATE_DIR = "state"
STATE_FILE = os.path.join(STATE_DIR, "daily.json")


def fail(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def load_daily_spent():
    """Total nilai (ETH) yang sudah ditandatangani hari ini."""
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("date") == date.today().isoformat():
            return float(data.get("spent_eth", 0.0))
    except (OSError, ValueError, KeyError):
        pass
    return 0.0


def save_daily_spent(total):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"date": date.today().isoformat(), "spent_eth": total}, f)


def main():
    ap = argparse.ArgumentParser(
        description="okx-auto-sign: tanda tangan transaksi EVM otomatis."
    )
    ap.add_argument(
        "--tx",
        required=True,
        help='File JSON transaksi: {"to": "0x...", "value_eth": "0.001", "data": "0x"}',
    )
    ap.add_argument("--env", default=".env", help="File .env (default: .env)")
    ap.add_argument(
        "--live",
        action="store_true",
        help="Abaikan DRY_RUN dari .env dan tanda tangan langsung (hati-hati).",
    )
    args = ap.parse_args()

    try:
        cfg = config.load_config(args.env)
    except ValueError as e:
        fail(str(e))

    if not cfg["PRIVATE_KEY"]:
        fail("PRIVATE_KEY kosong. Isi file .env sendiri (lihat .env.example).")
    if not cfg["RPC_URL"]:
        fail("RPC_URL kosong. Isi file .env sendiri.")

    w3 = Web3(Web3.HTTPProvider(cfg["RPC_URL"]))
    if not w3.is_connected():
        fail(f"tidak bisa terhubung ke RPC {cfg['RPC_URL']}")

    chain_id = w3.eth.chain_id
    if chain_id not in cfg["ALLOWED_CHAINS"]:
        fail(f"chain {chain_id} tidak ada di ALLOWED_CHAINS {sorted(cfg['ALLOWED_CHAINS'])}")
    if chain_id != cfg["CHAIN_ID"]:
        fail(
            f"chain RPC ({chain_id}) tidak sama dengan CHAIN_ID di .env ({cfg['CHAIN_ID']})"
        )

    try:
        with open(args.tx, "r", encoding="utf-8") as f:
            tx_spec = json.load(f)
    except (OSError, ValueError) as e:
        fail(f"tidak bisa membaca {args.tx}: {e}")

    to = tx_spec.get("to", "")
    if not w3.is_address(to):
        fail(f"alamat tujuan tidak valid: {to}")
    to = w3.to_checksum_address(to)
    if to.lower() not in cfg["ALLOWED_TO"]:
        fail(
            f"alamat tujuan {to} tidak ada di ALLOWED_TO "
            "(kosong = tolak semua). Isi ALLOWED_TO di .env dulu."
        )

    try:
        value_wei = w3.to_wei(str(tx_spec.get("value_eth", "0")), "ether")
    except Exception as e:
        fail(f"value_eth tidak valid: {e}")
    value_eth = float(w3.from_wei(value_wei, "ether"))

    if value_eth > cfg["MAX_TX_VALUE_ETH"]:
        fail(
            f"nilai {value_eth} ETH melebihi MAX_TX_VALUE_ETH "
            f"{cfg['MAX_TX_VALUE_ETH']} ETH"
        )

    spent = load_daily_spent()
    if spent + value_eth > cfg["DAILY_LIMIT_ETH"]:
        fail(
            f"total harian {spent + value_eth} ETH melebihi DAILY_LIMIT_ETH "
            f"{cfg['DAILY_LIMIT_ETH']} ETH (sudah terpakai {spent} ETH hari ini)"
        )

    data = tx_spec.get("data", "0x") or "0x"
    account = w3.eth.account.from_key(cfg["PRIVATE_KEY"])
    sender = account.address

    tx = {
        "from": sender,
        "to": to,
        "value": value_wei,
        "data": data,
        "chainId": chain_id,
        "nonce": w3.eth.get_transaction_count(sender),
    }
    try:
        tx["gas"] = w3.eth.estimate_gas(tx)
    except Exception as e:
        fail(f"estimasi gas gagal (transaksi kemungkinan revert): {e}")
    tx["gasPrice"] = w3.eth.gas_price

    fee_eth = float(w3.from_wei(tx["gas"] * tx["gasPrice"], "ether"))

    # Simulasi dulu: kalau revert, berhenti dan jangan tanda tangan.
    try:
        w3.eth.call(tx, "latest")
    except Exception as e:
        fail(f"simulasi eth_call gagal (transaksi kemungkinan revert): {e}")

    print(
        f"chain={chain_id} from={sender} to={to} "
        f"value={value_eth} ETH est_fee={fee_eth:.6f} ETH"
    )

    dry_run = cfg["DRY_RUN"] and not args.live
    if dry_run:
        print(
            "[DRY-RUN] Simulasi lolos. Tidak ada yang ditandatangani. "
            "Pakai --live (atau DRY_RUN=false) untuk benar-benar tanda tangan."
        )
        return 0

    signed = account.sign_transaction(tx)
    raw = getattr(signed, "raw_transaction", None) or getattr(
        signed, "rawTransaction", None
    )
    tx_hash = w3.eth.send_raw_transaction(raw)
    print(f"TERKIRIM tx_hash={tx_hash.hex()}")
    save_daily_spent(spent + value_eth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
