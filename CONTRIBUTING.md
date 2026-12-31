# Contributing

Issues and pull requests are welcome.

Ground rules:

- **Stdlib-only core.** QR rendering stays behind the optional `[qr]` extra
  and a lazy import; link generation must work with zero installs.
- **Never weaken validation silently.** A warning (unknown PSP handle,
  amount above Rs 1,00,000) is for things apps decide; an error is for
  things that are malformed. Keep that split.
- Add a test per behavior change: `python -m unittest discover -s tests -v`.
- Do not add network calls, analytics, or anything that phones home with a
  payment link. Offline is a feature.
