# Security

`upi-link-kit` runs locally and makes no network calls. It validates the
*format* of UPI links/VPAs; it cannot verify that a handle belongs to a
person — that check happens in the payer's UPI app.

Found a validation bypass (a malformed or tampered link that parses as
valid)? Open a private security advisory on GitHub, or email
sahilxteam@gmail.com. Please include the exact link string that slipped
through. Do not file it publicly until fixed.
