import unittest

from upi_link_kit.core import (
    build_upi_link,
    parse_upi_link,
    validate_amount,
    validate_vpa,
)


class VpaTest(unittest.TestCase):
    def test_valid_vpas(self):
        for vpa in ("shop@okhdfcbank", "9876543210@ybl", "a.b-c_d@paytm", "x1@axl"):
            self.assertTrue(validate_vpa(vpa).ok, vpa)

    def test_invalid_vpas(self):
        for vpa in ("no-at-sign", "a@b@ybl", "@ybl", "shop@", "s@ybl", "shop @ybl", ""):
            self.assertFalse(validate_vpa(vpa).ok, vpa)

    def test_unknown_handle_warns_but_passes(self):
        result = validate_vpa("shop@totallynewbank")
        self.assertTrue(result.ok)
        self.assertTrue(any("unknown handle" in w for w in result.warnings))

    def test_double_dot_local_rejected(self):
        self.assertFalse(validate_vpa("sh..op@ybl").ok)


class AmountTest(unittest.TestCase):
    def test_valid_amounts(self):
        for amount in ("1", "499.50", "100000"):
            self.assertTrue(validate_amount(amount).ok, amount)

    def test_invalid_amounts(self):
        for amount in ("0", "-5", "10.999", "not-a-number", "2000000"):
            self.assertFalse(validate_amount(amount).ok, amount)

    def test_above_standard_limit_warns(self):
        result = validate_amount("150000")
        self.assertTrue(result.ok)
        self.assertTrue(any("1,00,000" in w for w in result.warnings))


class BuildParseTest(unittest.TestCase):
    def test_roundtrip(self):
        link, _ = build_upi_link(
            "Shop@OkHDFCBank", "Sharma Store & Sons", "499.5",
            note="Order 1023", txn_ref="INV1023",
        )
        parsed = parse_upi_link(link)
        self.assertTrue(parsed.ok, parsed.validation.errors)
        self.assertEqual(parsed.payee_vpa, "shop@okhdfcbank")
        self.assertEqual(parsed.payee_name, "Sharma Store & Sons")
        self.assertEqual(parsed.amount, "499.50")
        self.assertEqual(parsed.txn_ref, "INV1023")

    def test_amount_canonical_two_decimals(self):
        link, _ = build_upi_link("shop@ybl", amount="10")
        self.assertIn("am=10.00", link)

    def test_invalid_build_raises(self):
        with self.assertRaises(ValueError):
            build_upi_link("not-a-vpa")
        with self.assertRaises(ValueError):
            build_upi_link("shop@ybl", amount="-1")
        with self.assertRaises(ValueError):
            build_upi_link("shop@ybl", txn_ref="has spaces!")
        with self.assertRaises(ValueError):
            build_upi_link("shop@ybl", currency="USD")

    def test_duplicate_param_is_tamper_error(self):
        parsed = parse_upi_link("upi://pay?pa=shop@ybl&pa=evil@ybl&am=10")
        self.assertFalse(parsed.ok)
        self.assertTrue(any("duplicate" in e for e in parsed.validation.errors))

    def test_wrong_scheme_rejected(self):
        self.assertFalse(parse_upi_link("https://pay.example.com").ok)

    def test_missing_pa_rejected(self):
        self.assertFalse(parse_upi_link("upi://pay?am=10").ok)

    def test_missing_name_warns(self):
        parsed = parse_upi_link("upi://pay?pa=shop@ybl&am=10")
        self.assertTrue(parsed.ok)
        self.assertTrue(any("payee name" in w for w in parsed.validation.warnings))


if __name__ == "__main__":
    unittest.main()
