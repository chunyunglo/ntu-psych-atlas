from atlas import required

PAGE = '''<form><input type="hidden" name="__VIEWSTATE" value="abc&amp;1">
<select name="ctl00$MainContent$ddlYear"><option value="">請選擇入學年度</option><option value="115">115</option><option value="114">114</option><option value="113">113</option></select>
<select name="ctl00$MainContent$ddlDept"><option value="">請選擇系所</option><option value="1010">1010 中國文學系</option><option value="2070">2070 心理學系</option></select>
<p>本系學士班畢業最低學分為 128 學分。</p>
<table><tr><th>課號</th><th>課程識別碼</th><th>課程名稱</th><th>學分</th><th>必修認可範圍</th></tr>
<tr><td>Psy1001</td><td>207 10010</td><td>普通心理學（上）</td><td>3</td><td>本系開設</td></tr>
<tr><td>Psy2001</td><td>207 20010</td><td>心理及教育統計學（上）</td><td>3</td><td></td></tr></table></form>'''


def test_form_and_selects():
    assert required.form_state(PAGE)["__VIEWSTATE"] == "abc&1"
    y, d = required.pick_selects(required.selects(PAGE))
    assert y.endswith("ddlYear") and d.endswith("ddlDept")


def test_parse_required():
    rows, diag, notes = required.parse_required(PAGE)
    assert [r["title"] for r in rows] == ["普通心理學（上）", "心理及教育統計學（上）"]
    assert rows[0]["credits"] == "3" and rows[0]["range"] == "本系開設"
    assert any("128" in n for n in notes)


NESTED = '''<table><tr><td><table class="top"><tr><th>課 號<br>課程識別碼</th><th>課程中文名稱</th><th>課程英文名稱</th><th>學分數</th><th>群組別</th><th>併修</th><th>必修認可範圍</th></tr></table>
<table><tr><td>Psy7001<br>227 M1234</td><td>實驗設計</td><td>Experimental Design</td><td>3</td><td></td><td></td><td>限本系課程</td></tr>
<tr><td>Psy8078<br>227 D1234</td><td>高等心理病理學</td><td>Adv</td><td>3</td><td>1</td><td></td><td>限本系課程</td></tr></table></td></tr></table>'''


def test_parse_nested_tables():
    rows, _, _ = required.parse_required(NESTED)
    assert [r["title"] for r in rows] == ["實驗設計", "高等心理病理學"]
    assert rows[1]["group"] == "1" and rows[0]["credits"] == "3"


UNCLOSED = """<table class='x'><tr><th>系訂必修</th><th>選修</th></tr><tr><td>8學分</td><td>16學分</td></tr></table>
<table class='totcrd-top-table' width='100%'><tr class='bt-line'><th style='text-align: center'>課 號<br />課程識別碼</th><th>課程中文名稱</th><th>課程英文名稱</th><th>學分數</th><th>群組別</th><th>併修</th><th>必修認可範圍</th></tr>
<tr class='bt-line'><td>Ethics7001<br />000 90010</td><td>學術倫理</td><td>Academic Ethics</td><td>0</td><td></td><td></td><td>不限本院(系)課程</td></tr>
<tr class='bt-line'><td>Psy7000<br />227 M0010</td><td>專題討論</td><td>Seminar</td><td>1</td><td></td><td></td><td>限本系課程</td></tr>
<div>footer"""


def test_parse_unclosed_table():
    rows, _, _ = required.parse_required(UNCLOSED)
    assert [r["title"] for r in rows] == ["學術倫理", "專題討論"]


NOCLOSE = """<table class='totcrd-top-table'><tr class='bt-line'><th>課 號<br />課程識別碼</th><th>課程中文名稱</th><th>課程英文名稱</th><th>學分數</th><th>群組別</th><th>併修</th><th>必修認可範圍</th>
<tr class='bt-line'><td>Ethics7001<br />000 90010</td><td>學術倫理</td><td>Academic Ethics</td><td>0</td><td></td><td></td><td>不限</td>
<tr class='bt-line'><td>Psy7000<br />227 M0010</td><td>專題討論</td><td>Seminar</td><td>1</td><td></td><td></td><td>限本系課程</td>
<tr class='bt-line'><td>Psy7001<br />227 M0020</td><td>實驗設計</td><td>Design</td><td>3</td><td>1</td><td></td><td>限本系課程</td></table>"""


def test_parse_rows_without_closing_tags():
    rows, _, _ = required.parse_required(NOCLOSE)
    assert [r["title"] for r in rows] == ["學術倫理", "專題討論", "實驗設計"]
    assert rows[2]["group"] == "1"
