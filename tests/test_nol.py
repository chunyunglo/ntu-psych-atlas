import unittest

from atlas import nol

PAGE = ('<table><tr><th>流水號</th><th>課號</th><th>班次</th><th>課程名稱 查看課程大綱 領域專長 學分</th>'
        '<th>必/選修</th><th>授課教師</th><th>時間教室</th></tr>'
        '<tr><td>12345</td><td>Psy1001</td><td>01</td><td><a href="print_table.php?x=1">普通心理學上</a></td><td></td>'
        '<td>3.0</td><td>必修</td><td>周泰立</td><td>二3,4(心理南館)</td></tr></table>')


class NolTest(unittest.TestCase):
    def test_parse_by_header_names(self):
        recs, diag = nol.parse_offerings(nol.decode(PAGE.encode("big5")),
                                         nol.NOL_BASE + "x", "115-1", "2070", "2026-12-14")
        self.assertTrue(diag.startswith("header ok, 1 courses"))
        self.assertEqual(recs[0]["title"], "普通心理學上")
        self.assertEqual(recs[0]["teacher"], "周泰立")
        self.assertEqual(recs[0]["credits"], "3.0")
        self.assertTrue(recs[0]["source_url"].endswith("print_table.php?x=1"))

    def test_missing_header_reports(self):
        recs, diag = nol.parse_offerings("<table><tr><td>x</td></tr></table>", "u", "115-1", "2070", "d")
        self.assertEqual(recs, [])
        self.assertIn("no header row", diag)


if __name__ == "__main__":
    unittest.main()
