import base64
import unittest
from lab import run


def upload(name, data):
    return {"name": name, "base64": base64.b64encode(data).decode("ascii")}

class RoundtripLabTests(unittest.TestCase):
    def test_real_export_comparison(self):
        json_source = b'[{"id":"0007","qty":7},{"id":"0009","qty":null}]'
        csv_export = b'id,qty\r\n7,7\r\n0009,\r\n'
        report = run({"files": [upload("input.json", json_source), upload("export.csv", csv_export)]})
        self.assertEqual(report["row_count"], 2)
        self.assertEqual(report["finding_count"], 3)
        self.assertEqual(report["findings"][-1]["column"], "id")

    def test_extra_missing_header_and_ragged(self):
        result = run({"text": '[{"a":"x","b":"y"}]', "files": [upload("x.csv", b'b,c\r\nz\r\n')]})
        self.assertEqual({x["kind"] for x in result["findings"]},
                         {"row_width", "missing_column", "unexpected_column", "cell_mismatch"})

    def test_invalid_inputs(self):
        for text in ("{}", "[", '[{"id":1,"id":2}]', '[{"amount":1e999}]', '[{"x":[1]}]'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                run({"text": text})
        with self.assertRaisesRegex(ValueError, "distinct"):
            run({"text": '[{"a":"x"}]', "files": [upload("x.csv", b'a,a\nx,x\n')]})
