"""CLI: generate / parse / validate / batch."""

from __future__ import annotations

import argparse
import json
import sys

from upi_link_kit import __version__
from upi_link_kit.batch import BatchError, read_entries, write_batch
from upi_link_kit.core import build_upi_link, parse_upi_link, validate_vpa
from upi_link_kit.qr import make_qr_png


def _print_validation(errors: list[str], warnings: list[str]) -> None:
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)


def _cmd_generate(args: argparse.Namespace) -> int:
    try:
        link, validation = build_upi_link(
            payee_vpa=args.payee_vpa,
            payee_name=args.payee_name,
            amount=args.amount,
            note=args.note,
            txn_ref=args.txn_ref,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _print_validation([], validation.warnings)

    if args.qr_out:
        try:
            make_qr_png(link, args.qr_out)
        except RuntimeError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(f"QR written to {args.qr_out}", file=sys.stderr)

    if args.json:
        print(json.dumps({"link": link, "warnings": validation.warnings}, indent=2))
    else:
        print(link)
    return 0


def _cmd_parse(args: argparse.Namespace) -> int:
    parsed = parse_upi_link(args.link)
    _print_validation(parsed.validation.errors, parsed.validation.warnings)
    if args.json:
        print(json.dumps(parsed.to_dict(), indent=2, ensure_ascii=False))
    else:
        if parsed.payee_vpa:
            print(f"Payee VPA : {parsed.payee_vpa}")
        if parsed.payee_name:
            print(f"Payee name: {parsed.payee_name}")
        if parsed.amount:
            print(f"Amount    : Rs {parsed.amount}")
        if parsed.note:
            print(f"Note      : {parsed.note}")
        if parsed.txn_ref:
            print(f"Txn ref   : {parsed.txn_ref}")
        if parsed.extras:
            print(f"Extras    : {parsed.extras}")
        print(f"Valid     : {'yes' if parsed.ok else 'NO'}")
    return 0 if parsed.ok else 2


def _cmd_validate(args: argparse.Namespace) -> int:
    validation = validate_vpa(args.vpa)
    _print_validation(validation.errors, validation.warnings)
    print(f"{args.vpa}: {'valid' if validation.ok else 'invalid'}")
    return 0 if validation.ok else 2


def _cmd_batch(args: argparse.Namespace) -> int:
    try:
        entries = read_entries(args.csv)
    except (BatchError, FileNotFoundError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for entry in entries:
        for warning in entry["warnings"]:
            print(f"warning: {entry['id']}: {warning}", file=sys.stderr)
    try:
        written = write_batch(entries, args.out_dir, with_qr=args.qr)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {len(entries)} UPI link(s) to {args.out_dir}:")
    for path in written:
        print(f"  {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="upi-link-kit",
        description="Generate, parse and validate UPI payment links "
        "(upi://pay?...) offline. QR printing is optional.",
    )
    parser.add_argument(
        "--version", action="version", version=f"upi-link-kit {__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Build a UPI payment link")
    gen.add_argument("--payee-vpa", required=True, help="Payee UPI ID, e.g. shop@okhdfcbank")
    gen.add_argument("--payee-name", help="Payee display name (pn), e.g. 'Sharma Store'")
    gen.add_argument("--amount", help="Amount in rupees, e.g. 499 or 499.50")
    gen.add_argument("--note", help="Short note the payer sees (max 80 chars)")
    gen.add_argument("--txn-ref", help="Transaction reference: 1-35 letters/digits")
    gen.add_argument("--qr-out", metavar="FILE", help="Also save a QR PNG of the link")
    gen.add_argument("--json", action="store_true", help="Print JSON instead of the raw link")
    gen.set_defaults(func=_cmd_generate)

    parse = sub.add_parser("parse", help="Inspect and validate a UPI link")
    parse.add_argument("link", help="The upi://pay?... link to check")
    parse.add_argument("--json", action="store_true", help="Print JSON")
    parse.set_defaults(func=_cmd_parse)

    val = sub.add_parser("validate", help="Check one payee UPI ID (VPA)")
    val.add_argument("vpa", help="e.g. shop@okhdfcbank")
    val.set_defaults(func=_cmd_validate)

    batch = sub.add_parser("batch", help="Turn an invoices CSV into links (+QRs)")
    batch.add_argument("csv", help="CSV with vpa (+name/amount/note/ref) columns")
    batch.add_argument("--out-dir", default="upi-links", help="Output directory")
    batch.add_argument("--qr", action="store_true", help="Also write one QR PNG per row")
    batch.set_defaults(func=_cmd_batch)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
