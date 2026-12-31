import os
import tempfile
import unittest

from upi_link_kit.batch import BatchError, read_entries, write_batch
from upi_link_kit.core import parse_upi_link


class BatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def write_csv(self, text):
        path = os.path.join(self.tmp.name, "invoices.csv")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_valid_csv(self):
        path = self.write_csv(
            "id,vpa,name,amount,note\n"
            "INV-1,shop@okhdfcbank,Sharma Store,499,Order 1\n"
            "INV-2,9876543210@ybl,,1200.50,\n"
        )
        entries = read_entries(path)
        self.assertEqual([e["id"] for e in entries], ["INV-1", "INV-2"])
        parsed = parse_upi_link(entries[0]["link"])
        self.assertTrue(parsed.ok)
        self.assertEqual(parsed.amount, "499.00")

    def test_bad_row_fails_whole_batch(self):
        path = self.write_csv(
            "id,vpa,amount\nINV-1,shop@okhdfcbank,10\nINV-2,bad-vpa,20\n"
        )
        with self.assertRaises(BatchError) as ctx:
            read_entries(path)
        self.assertIn("row 3", str(ctx.exception))

    def test_missing_vpa_column(self):
        path = self.write_csv("id,amount\n1,10\n")
        with self.assertRaises(BatchError):
            read_entries(path)

    def test_write_batch_outputs(self):
        entries = [{"id": "INV-1", "link": "upi://pay?pa=shop@ybl", "warnings": []}]
        out = os.path.join(self.tmp.name, "out")
        written = write_batch(entries, out)
        self.assertTrue(os.path.exists(os.path.join(out, "links.txt")))
        self.assertTrue(os.path.exists(os.path.join(out, "links.json")))
        self.assertEqual(len(written), 2)


if __name__ == "__main__":
    unittest.main()
