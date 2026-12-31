"""Optional QR PNG rendering. The only non-stdlib feature in the project,
kept behind lazy import so link generation works with zero installs."""

from __future__ import annotations


def make_qr_png(link: str, out_path: str) -> str:
    """Render a UPI link as a QR PNG. Raises RuntimeError without `qrcode`."""
    try:
        import qrcode
    except ImportError as exc:
        raise RuntimeError(
            "QR generation needs the 'qrcode' package: "
            "pip install 'upi-link-kit[qr]'"
        ) from exc
    qr = qrcode.QRCode(border=2, box_size=10)
    qr.add_data(link)
    qr.make(fit=True)
    qr.make_image().save(out_path)
    return out_path
