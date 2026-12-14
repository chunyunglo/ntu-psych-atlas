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
