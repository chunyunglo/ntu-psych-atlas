import json
import tempfile
import unittest
from pathlib import Path

from atlas import build as builder
from atlas import parsers
from atlas.crawler import Store, page_hash

FIXTURES = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).parent.parent


def fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


class ParserTests(unittest.TestCase):
    def test_awards_listing_dates_and_sources(self):
        records = parsers.parse_listing(
            fixture("awards.html"),
            "https://www.psy.ntu.edu.tw/index.php/homepage/awards",
            "awards", "2026-12-13")
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["date"], "2026-05-07")
        self.assertIn("黃從仁", records[0]["title"])
        self.assertTrue(records[0]["source_url"].startswith("https://www.psy.ntu.edu.tw/"))
        self.assertEqual(records[0]["fetched_on"], "2026-12-13")

    def test_talks_roc_date_in_title(self):
        records = parsers.parse_listing(
            fixture("talks.html"),
            "https://www.psy.ntu.edu.tw/index.php/homepage/speech",
            "talks", "2026-12-13")
        self.assertEqual([r["date"] for r in records], ["2026-03-18", "2026-02-05"])

    def test_course_detail_fields(self):
        record = parsers.parse_course_detail(
            fixture("course.html"),
            "https://course.ntu.edu.tw/courses/114-1/38181", "2026-12-13")
        self.assertEqual(record["title"], "心理與神經資訊學")
        self.assertEqual(record["semester"], "114-1")
        self.assertEqual(record["code"], "Psy5261")
        self.assertEqual(record["credits"], 3)
        self.assertEqual(record["requirement"], "選修")
        self.assertEqual(record["direction"], "計算與資訊")

    def test_course_links_extraction(self):
        html = '<a href="/courses/114-1/38181">a</a><a href="/about">b</a>'
        links = parsers.parse_course_links(html, "https://course.ntu.edu.tw/search/dept")
        self.assertEqual(links, ["https://course.ntu.edu.tw/courses/114-1/38181"])

    def test_faculty_list_skips_nav(self):
        html = ('<a href="/index.php/members/faculty/fulltime-faculty">專任教授</a>'
                '<a href="/index.php/members/faculty/fulltime-faculty/1966-hsu">徐永豐</a>')
        records = parsers.parse_faculty_list(
            html, "https://www.psy.ntu.edu.tw/index.php/members/faculty/fulltime-faculty",
            "2026-12-13")
        self.assertEqual([r["name"] for r in records], ["徐永豐"])


class StoreTests(unittest.TestCase):
    def test_hash_change_detection_and_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "data.json", Path(tmp) / "state.json")
            self.assertTrue(store.changed("https://example.test", "<p>a</p>"))
            self.assertFalse(store.changed("https://example.test", "<p>a</p>"))
            self.assertTrue(store.changed("https://example.test", "<p>b</p>"))
            record = {"id": "1", "title": "t", "date": "2026-01-01"}
            self.assertEqual(store.merge("news", [record]), 1)
            self.assertEqual(store.merge("news", [record]), 0)
            self.assertEqual(page_hash("x"), page_hash("x"))


class BuildTests(unittest.TestCase):
    def test_sample_build_outputs_and_seo(self):
        data = json.loads((ROOT / "data" / "sample.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            written = builder.build(data, Path(tmp))
            for name in ["index.html", "news.html", "talks.html", "awards.html",
                         "faculty.html", "courses.html", "fields.html", "faq.html",
                         "admissions.html", "contact.html", "sitemap.xml", "robots.txt"]:
                self.assertIn(name, written)
                self.assertTrue((Path(tmp) / name).exists(), name)
            index = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            self.assertIn("非官方", index)
            self.assertIn("https://www.psy.ntu.edu.tw/", index)
            self.assertIn('property="og:title"', index)
            self.assertIn("application/ld+json", index)
            faculty = (Path(tmp) / "faculty.html").read_text(encoding="utf-8")
            for name in ["徐永豐", "陳品豪", "黃從仁", "葉素玲", "林耀盛"]:
                self.assertIn(name, faculty)
            courses = (Path(tmp) / "courses.html").read_text(encoding="utf-8")
            self.assertIn("全部課程", courses)
            sitemap = (Path(tmp) / "sitemap.xml").read_text(encoding="utf-8")
            # sitemap lists served URLs (no .html) and leaves out alias pages
            self.assertIn("/people</loc>", sitemap)
            self.assertNotIn(".html", sitemap)
            self.assertNotIn("/faculty</loc>", sitemap)
            self.assertIn('rel="canonical" href="https://ntu-psych-atlas.pages.dev/people"', faculty)
            self.assertTrue((Path(tmp) / "404.html").exists())
            self.assertIn("非官方", (Path(tmp) / "llms.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class DetailParserTests(unittest.TestCase):
    HTML = """<html><body>Skip to content
    <div>吳宗祐 Wu, Tsung-Yu</div><div>職稱:</div><div>教授</div>
    <div>研究領域:</div><div>工商心理學</div>
    <div>研究興趣:</div><div>組織心理學／人力資源管理</div>
    <div>學歷:</div><div>2003 國立臺灣大學心理學研究所博士</div>
    <div>期刊論文 Publications</div>
    <div>Wu, T.-Y. (2019). A sufficiently long publication title here. Journal.</div>
    </body></html>"""

    def test_faculty_detail_and_classification(self):
        det = parsers.parse_faculty_detail(
            self.HTML, "https://www.psy.ntu.edu.tw/x/315-wu", "2026-12-13")
        self.assertEqual(det["title"], "教授")
        self.assertEqual(det["field"], "工商心理學")
        self.assertIn("組織心理學", det["interests"])
        self.assertEqual(len(det["publications"]), 1)
        cl = parsers.classify_faculty(det)
        self.assertEqual(cl["direction"], "工商")
        self.assertIn("工商心理學", cl["direction_basis"])

    def test_section_page_links_and_downloads(self):
        html = ('<body>Skip to content<div>常用表單說明文字，長度足夠的段落內容在這裡。</div>'
                '<a href="/files/form.pdf">申請表</a>'
                '<a href="/index.php/homepage/news">最新消息</a></body>')
        sec = parsers.parse_section_page(
            html, "https://www.psy.ntu.edu.tw/index.php/common-information/forms",
            "2026-12-13", "常用資訊", "常用表單")
        self.assertEqual(len(sec["downloads"]), 1)
        self.assertTrue(sec["lines"])


class ItemDetailParserTests(unittest.TestCase):
    URL = "https://www.psy.ntu.edu.tw/index.php/homepage/news/9999-test"

    def detail(self):
        return parsers.parse_item_detail(
            fixture("item-detail.html"), self.URL, "2026-12-14")

    def test_boilerplate_removed_body_kept(self):
        det = self.detail()
        joined = "\n".join(det["body_lines"])
        self.assertIn("本活動開放全校師生參加", joined)
        for junk in ("©2015", "羅斯福路", "最佳解析度", "回首頁",
                     "PsycINFO", "古典儀器", "TOP", "12/01/2026"):
            self.assertNotIn(junk, joined)
        self.assertEqual(det["detail_status"], "ok")
        self.assertEqual(det["detail_fetched_on"], "2026-12-14")

    def test_location_time_and_deadline(self):
        det = self.detail()
        self.assertEqual(det["location"], "南館 N100")
        self.assertEqual(det["event_time"], "115年12月20日(日) 14:00-16:00")
        # Deadline context (截止) wins; the bare event date is not used.
        self.assertEqual(det["deadline"], "2026-12-18")

    def test_links_and_downloads_body_only(self):
        det = self.detail()
        self.assertEqual([l["url"] for l in det["links"]],
                         ["https://example.ntu.edu.tw/event"])
        download_urls = [d["url"] for d in det["downloads"]]
        self.assertIn("https://www.psy.ntu.edu.tw/download/form/test.pdf",
                      download_urls)
        self.assertIn(
            "https://www.psy.ntu.edu.tw/index.php/homepage/news/download/999_abc",
            download_urls)
        # Generic "pdf檔" anchor labelled with the preceding form name.
        self.assertTrue(any("申請表" in d["text"] for d in det["downloads"]))

    def test_no_deadline_without_context_or_year(self):
        html = ('<div class="itemFullText"><p>活動於2026年12月20日舉行，'
                '請於12月18日前報名。</p></div>')
        det = parsers.parse_item_detail(html, self.URL, "2026-12-14")
        self.assertIsNone(det["deadline"])
        self.assertIsNone(det["location"])
        self.assertIsNone(det["event_time"])

    def test_roc_deadline_and_caps(self):
        long_para = "研" * 900
        html = ('<div class="itemFullText"><p>意者請於115年12月25日之前寄送資料。</p>'
                + "".join(f"<p>{long_para}{i}</p>" for i in range(20))
                + "</div>")
        det = parsers.parse_item_detail(html, self.URL, "2026-12-14")
        self.assertEqual(det["deadline"], "2026-12-25")
        self.assertLessEqual(
            sum(len(l) for l in det["body_lines"]),
            parsers.DETAIL_MAX_TOTAL_CHARS)
        self.assertTrue(all(len(l) <= parsers.DETAIL_MAX_LINE_CHARS
                            for l in det["body_lines"]))

    def test_audience_inference(self):
        from atlas.crawler import infer_audience
        self.assertEqual(infer_audience("博士班資格考核")[0], "博士班")
        self.assertEqual(infer_audience("研究生常用表格")[0], "研究生")
        self.assertEqual(infer_audience("教師常用表單")[0], "教師")
        self.assertEqual(infer_audience("學士論文獎")[0], "大學部")
        audience, basis = infer_audience("書卷獎")
        self.assertEqual(audience, "全體")
        self.assertIn("預設全體", basis)


class FairnessAndCompletenessTests(unittest.TestCase):
    STAFF = """<div class="item-page"><table><tr><td>姓名</td><td>業務</td>
    <td>辦公室</td><td>電話</td></tr><tr><td>王小明</td><td>教務、課務</td>
    <td>N109</td><td>02-33663119</td></tr></table></div><div id="ja-navhelper"></div>"""

    def test_staff_table_keeps_names(self):
        staff = parsers.parse_staff(self.STAFF, "https://x/staff", "2026-12-14")
        self.assertEqual(staff[0]["name"], "王小明")
        self.assertEqual(staff[0]["duty"], "教務、課務")
        self.assertEqual(staff[0]["phone"], "02-33663119")

    def test_subpage_links_same_section_only(self):
        html = ('<span class="catItemDateCreated"> 02/01/2021 </span>'
                '<h3 class="catItemTitle"><a href="/index.php/activity/sunnycamps/1-a">營隊一</a></h3>'
                '<a href="/index.php/activity/sport-team/2-b">別的欄目</a>'
                '<a href="/index.php/activity/sunnycamps/3-c">營隊三</a>')
        links = parsers.parse_subpage_links(
            html, "https://www.psy.ntu.edu.tw/index.php/activity/sunnycamps",
            "/index.php/activity/sunnycamps")
        self.assertEqual([l["text"] for l in links], ["營隊一", "營隊三"])
        self.assertEqual(links[0]["date"], "2021-02-01")

    def test_spotlight_rotation_is_equal_exposure(self):
        import re
        from datetime import date, timedelta
        faculty = [{"name": f"老師{i:02d}", "slug": f"t{i}"} for i in range(10)]
        data = {"faculty": faculty}
        seen = {}
        start = date(2026, 1, 1)
        k, n = 4, len(faculty)
        cycle = -(-n // k)
        for d in range(cycle * 6):
            html = builder.spotlight_html(data, (start + timedelta(days=d)).isoformat(), k)
            initial = html.split('id="spotlight"')[1].split("<script")[0]
            for slug in re.findall(r'faculty/(t\d+)\.html', initial):
                seen[slug] = seen.get(slug, 0) + 1
        self.assertEqual(len(seen), n)
        self.assertLessEqual(max(seen.values()) - min(seen.values()), 6)

    def test_pathway_lists_every_teacher_in_field(self):
        faculty = [{"name": f"老師{i}", "slug": f"t{i}", "direction": "臨床"}
                   for i in range(11)]
        path = next(p for p in builder.PATHWAYS if p["id"] == "clinical")
        self.assertEqual(len(builder.pathway_teachers({"faculty": faculty}, path)), 11)

    def test_no_single_teacher_named_in_curated_copy(self):
        import json as _json
        text = _json.dumps([builder.PATHWAYS, builder.FINDER], ensure_ascii=False)
        data = _json.loads((ROOT / "data" / "atlas.json").read_text(encoding="utf-8"))
        for f in data["faculty"]:
            self.assertNotIn(builder.zh_name(f), text)


class PrettyLinkTests(unittest.TestCase):
    def test_internal_links_skip_the_html_redirect(self):
        cases = {
            '<a href="people.html">': '<a href="people">',
            '<a href="../index.html#x">': '<a href="../#x">',
            '<a href="index.html">': '<a href="./">',
            '<a href="/en/index.html">': '<a href="/en/">',
            '<a href="people.html?direction=a">': '<a href="people?direction=a">',
            '<form action="search.html">': '<form action="search">',
            '{"url": "faculty/a.html"}': '{"url": "faculty/a"}',
            '<a href="https://x.org/a.html">': '<a href="https://x.org/a.html">',
            '<a href="//cdn.x/a.html">': '<a href="//cdn.x/a.html">',
        }
        for src, want in cases.items():
            self.assertEqual(builder.pretty_links(src), want)
