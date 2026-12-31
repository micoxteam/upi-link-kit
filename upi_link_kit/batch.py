"""Batch invoice CSV -> UPI links. All rows validated before anything is
written, so a bad row never produces a half-finished set of QR codes."""

from __future__ import annotations

import csv
import os
import re

from upi_link_kit.core import build_upi_link

# Accepted column spellings (case-insensitive) so spreadsheets exported from
# Excel/Sheets with friendly headers work without renaming.
_COLUMNS = {
    "vpa": "payee_vpa", "payee_vpa": "payee_vpa", "upi_id": "payee_vpa",
    "name": "payee_name", "payee_name": "payee_name", "customer": "payee_name",
    "amount": "amount", "am": "amount", "rs": "amount",
    "note": "note", "tn": "note", "description": "note",
    "txn_ref": "txn_ref", "tr": "txn_ref", "ref": "txn_ref",
    "id": "id", "invoice_no": "id", "invoice": "id", "sr_no": "id",
}


class BatchError(ValueError):
    """Raised when any CSV row fails validation; nothing is written."""


def read_entries(csv_path: str) -> list[dict]:
    """Validate every row and return [{id, link, warnings}] entries."""
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise BatchError(f"{csv_path}: empty CSV (no header row)")
        header = {}
        for name in reader.fieldnames:
            key = _COLUMNS.get((name or "").strip().lower())
            if key:
                header[name] = key
        if "payee_vpa" not in header.values():
            raise BatchError(
                f"{csv_path}: no VPA column found (use vpa / payee_vpa / upi_id)"
            )

        entries: list[dict] = []
        problems: list[str] = []
        for lineno, row in enumerate(reader, start=2):
            values = {
                header[k]: (v or "").strip()
                for k, v in row.items()
                if k in header and (v or "").strip()
            }
            if not values:
                continue  # blank line in the spreadsheet
            entry_id = values.get("id") or str(lineno - 1)
            try:
                link, validation = build_upi_link(
                    payee_vpa=values.get("payee_vpa", ""),
                    payee_name=values.get("payee_name") or None,
                    amount=values.get("amount") or None,
                    note=values.get("note") or None,
                    txn_ref=values.get("txn_ref") or None,
                )
            except ValueError as exc:
                problems.append(f"row {lineno} (id={entry_id}): {exc}")
                continue
            entries.append(
                {"id": entry_id, "link": link, "warnings": validation.warnings}
            )

    if problems:
        raise BatchError("batch not written, fix these rows:\n" + "\n".join(problems))
    if not entries:
        raise BatchError(f"{csv_path}: no data rows found")
    return entries


def _safe_filename(entry_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", entry_id).strip("-")
    return cleaned or "entry"


def write_batch(entries: list[dict], out_dir: str, with_qr: bool = False) -> list[str]:
    """Write links.txt + links.json (and one QR PNG per entry if with_qr)."""
    from upi_link_kit.qr import make_qr_png

    os.makedirs(out_dir, exist_ok=True)
    written: list[str] = []

    txt_path = os.path.join(out_dir, "links.txt")
    with open(txt_path, "w", encoding="utf-8") as fh:
        for entry in entries:
            fh.write(f"{entry['id']}\t{entry['link']}\n")
    written.append(txt_path)

    import json

    json_path = os.path.join(out_dir, "links.json")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(entries, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    written.append(json_path)

    if with_qr:
        qr_dir = os.path.join(out_dir, "qr")
        os.makedirs(qr_dir, exist_ok=True)
        for entry in entries:
            png = os.path.join(qr_dir, f"{_safe_filename(entry['id'])}.png")
            written.append(make_qr_png(entry["link"], png))
    return written
