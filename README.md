# upi-link-kit

Offline UPI payment links (`upi://pay?…`) — generate, parse, validate, and
batch-print them for invoices. Built for the very Indian problem of a
mistyped UPI ID, a wrong amount (`am=4990` instead of `499`), or a QR code
that points to a handle nobody recognizes.

The core is pure Python standard library: no network calls, no accounts,
no API keys. QR PNG generation is an optional extra.

[![CI](https://github.com/micoxteam/upi-link-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/micoxteam/upi-link-kit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## Install

```bash
pip install git+https://github.com/micoxteam/upi-link-kit.git
# with QR PNG support:
pip install "upi-link-kit[qr]"

# or from a clone, no install needed:
git clone https://github.com/micoxteam/upi-link-kit.git
cd upi-link-kit
python -m upi_link_kit --help
```

## Commands

### Generate one link

```bash
upi-link-kit generate \
  --payee-vpa shop@okhdfcbank \
  --payee-name "Sharma Store" \
  --amount 499 \
  --note "Order 1023" \
  --txn-ref INV1023
# upi://pay?pa=shop%40okhdfcbank&pn=Sharma%20Store&am=499.00&cu=INR&tn=Order%201023&tr=INV1023

# also render a printable QR:
upi-link-kit generate --payee-vpa shop@okhdfcbank --amount 499 --qr-out shop-qr.png
```

### Check a link or UPI ID before you pay / share it

```bash
upi-link-kit parse "upi://pay?pa=shop@okhdfcbank&pn=Sharma%20Store&am=499.00&cu=INR"
upi-link-kit parse "upi://pay?pa=shop@okhdfcbank&am=499.00" --json
upi-link-kit validate shop@okhdfcbank
```

`parse` flags duplicate parameters (`pa=` twice — a classic tampered-QR
trick), non-UPI schemes, bad amounts, unknown PSP handles, and links with
no payee name. Exit code is `2` when a link is invalid, so it drops into
scripts and CI checks.

### Batch: invoices CSV → links (+QRs)

```bash
upi-link-kit batch examples/invoices.csv --out-dir out --qr
# out/links.txt  out/links.json  out/qr/INV-101.png …
```

CSV columns (any of the spellings work): `id`/`invoice_no`, `vpa`/`upi_id`,
`name`, `amount`, `note`, `txn_ref`. **Every row is validated first** — one
bad row aborts the batch and tells you exactly which line is wrong, instead
of printing 40 good QRs and 1 that sends money to a stranger.

## What it validates

- **VPA format** — `local@handle`, no spaces, no `..`, handle is a known PSP
  handle (unknown handles warn, they don't fail: new PSPs keep appearing).
- **Amount** — positive, at most 2 decimals, canonical `499.00` output.
  Amounts above Rs 1,00,000 warn: that is the standard per-transaction UPI
  limit (some merchant categories are allowed more, inside the app).
- **Transaction ref** — 1–35 letters/digits, per the UPI spec.
- **Link integrity** — duplicate query params, wrong scheme, non-INR
  currency, missing `pa`.

## Safety note (read this)

A well-formed link proves only that it is well-formed. It cannot prove the
handle belongs to the shop named in `pn=`. **Always verify the payee name
shown inside your UPI app** (GPay/PhonePe/Paytm) before confirming any
payment — this tool checks format, the app checks identity. Never pay a
QR someone sent you in chat without that name check.

## Development

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).
Security reports: [SECURITY.md](SECURITY.md).
