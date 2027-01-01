#!/usr/bin/env python3
"""Validator allowlist Volcano Rocker Babies — satu wallet satu presale stage.

Input CSV (export Tally/Tessera) dengan kolom:
  x_handle,wallet,stage,source,email,submitted_at
stage: GTD / FCFS / TEAM (team di luar form, untuk cek irisan)
Output: CSV bersih per stage (siap upload OpenSea: satu kolom address),
        log_gugur.csv (alasan tiap baris gugur), ringkasan di stdout.
Aturan terkunci: GTD maks 150 cap1, FCFS maks 150 wallet cap2 (=300),
team 30, irisan antar-stage wajib kosong, duplikat wallet (case-insensitive)
simpan submit valid pertama.
Pakai: python3 validasi_allowlist.py input.csv --outdir hasil/
"""
import argparse, csv, os, re, sys
from collections import defaultdict

WALLET_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
HANDLE_RE = re.compile(r"^@?[A-Za-z0-9_]{1,15}$")
ZERO = "0x" + "0" * 40
CAPS = {"GTD": 150, "FCFS": 150, "TEAM": 30}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--outdir", default="hasil-allowlist")
    ap.add_argument("--fcfs-max", type=int, default=150,
                    help="maks wallet FCFS (default 150 = 300/2, tanpa oversubscribe)")
    args = ap.parse_args()
    CAPS["FCFS"] = args.fcfs_max

    with open(args.input, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    # urut waktu submit bila ada, supaya "pertama" = paling awal
    rows.sort(key=lambda r: (r.get("submitted_at") or ""))

    bersih = defaultdict(list)   # stage -> [wallet lowercase]
    gugur = []                   # (baris, alasan)
    wallet_stage = {}            # wallet -> stage pertama yang diterima
    handle_wallets = defaultdict(set)

    for i, r in enumerate(rows, start=2):  # baris 1 = header
        wallet_raw = (r.get("wallet") or "").strip()
        wallet = wallet_raw.lower()
        handle = (r.get("x_handle") or "").strip().lstrip("@").lower()
        stage = (r.get("stage") or "").strip().upper()

        def tolak(alasan):
            gugur.append({"baris": i, "x_handle": handle, "wallet": wallet_raw,
                          "stage": stage, "alasan": alasan})

        if stage not in CAPS:
            tolak("stage_tidak_dikenal"); continue
        if not WALLET_RE.match(wallet_raw) or wallet == ZERO:
            tolak("wallet_tidak_valid"); continue
        if stage != "TEAM" and not HANDLE_RE.match((r.get("x_handle") or "").strip()):
            tolak("handle_tidak_valid"); continue
        if wallet in wallet_stage:
            prev = wallet_stage[wallet]
            tolak("duplikat_wallet" if prev == stage
                  else f"cross_stage_{prev}_ke_{stage}_satu_wallet_satu_stage")
            continue
        if len(bersih[stage]) >= CAPS[stage]:
            tolak(f"kuota_{stage.lower()}_penuh"); continue
        wallet_stage[wallet] = stage
        bersih[stage].append(wallet)
        if handle:
            handle_wallets[handle].add(wallet)

    # sinyal sybil: satu handle banyak wallet (review manual, bukan vonis)
    sybil = {h: sorted(w) for h, w in handle_wallets.items() if len(w) > 1}

    os.makedirs(args.outdir, exist_ok=True)
    for stage in CAPS:
        with open(os.path.join(args.outdir, f"allowlist-{stage.lower()}.csv"),
                  "w", newline="") as f:
            w = csv.writer(f); w.writerow(["address"])
            for addr in bersih[stage]:
                w.writerow([addr])
    with open(os.path.join(args.outdir, "log-gugur.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["baris", "x_handle", "wallet", "stage", "alasan"])
        w.writeheader(); w.writerows(gugur)

    # bukti irisan kosong
    irisan = (set(bersih["GTD"]) & set(bersih["FCFS"])) | \
             (set(bersih["GTD"]) & set(bersih["TEAM"])) | \
             (set(bersih["FCFS"]) & set(bersih["TEAM"]))
    print(f"GTD {len(bersih['GTD'])}/{CAPS['GTD']} cap1 | "
          f"FCFS {len(bersih['FCFS'])}/{CAPS['FCFS']} wallet cap2 "
          f"(maks {len(bersih['FCFS'])*2} token) | TEAM {len(bersih['TEAM'])}/{CAPS['TEAM']}")
    print(f"Gugur: {len(gugur)} baris (lihat log-gugur.csv)")
    print(f"Irisan antar-stage: {len(irisan)} wallet {'PASS' if not irisan else 'FAIL'}")
    if sybil:
        print(f"Sinyal sybil review manual: {len(sybil)} handle punya >1 wallet: "
              + ", ".join(f"@{h}({len(w)})" for h, w in sorted(sybil.items())))
    else:
        print("Sinyal sybil handle: bersih")
    return 1 if irisan else 0


if __name__ == "__main__":
    sys.exit(main())
