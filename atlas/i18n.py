"""Interface translations. Keys are the Chinese source strings (or, for long
paragraphs, an UPPERCASE key whose Chinese text lives in TR["zh"]).
Missing keys fall back to Chinese. Crawled official content is never
machine-translated here; translated pages mark it as original Chinese."""
from __future__ import annotations

ALL_LANGS = [("zh", "中文", "zh-Hant"), ("en", "English", "en"), ("ja", "日本語", "ja"),
             ("ko", "한국어", "ko"), ("de", "Deutsch", "de"), ("fr", "Français", "fr"),
             ("nl", "Nederlands", "nl"), ("es", "Español", "es"), ("it", "Italiano", "it"),
             ("vi", "Tiếng Việt", "vi"), ("id", "Bahasa Indonesia", "id")]

TR: dict[str, dict[str, str]] = {"zh": {
    "TRNOTE": "",
    "HOME_INTRO": "臺大心理學系成立於民國 38 年（1949 年），隸屬理學院，民國 50 年設立碩士班、民國 60 年設立博士班，"
                  "是台灣第一個心理學系。研究與教學涵蓋認知與知覺、生物、發展、人格與社會、計量、工商與臨床等領域。",
    "HERO_LEDE": "臺大心理系的師資、研究領域、課程、演講、表單與系所公告，加上臺大校務的行事曆與修業資訊，整理在同一個網站，不必再回官網逐頁翻找。",
    "CAMPUS_LEDE": "與心理系師生相關的臺大校級資訊：學年行事曆、教務處公告、理學院消息、獎學金、輔系雙主修與學程，以及招生資訊。資料每天自動更新，每筆附原始來源。",
    "HOME_SITE": "本站依官方網站的分類整理系上的公開資訊，並加上篩選、搜尋與交叉連結；每筆資料都附官方來源與抓取日期。",
    "LICENSE_NOTE": "台灣沒有「心理醫生」這個法定職稱。心理學系大學部畢業後，若要成為心理師，"
                    "須再取得臨床心理或諮商心理相關碩士學位、完成實習並通過國家考試；開立藥物的是精神科醫師。",
    "CAREERS_NOTE": "依官方網站 Q&A，本系大學部畢業生繼續升學的比例超過五成；就業則分布在需要心理學知識的各類工作。"
                    "以下依領域整理常見的進修與就業方向。",
    "PEOPLE_LEDE": "本系 {n} 位教師的研究領域、研究興趣、授課與實驗室資訊。排列方式與官方網站相同：先依聘任類別，再依職等，同職等依姓名筆畫。",
    "PEOPLE_NOTE": "可同時使用關鍵字、研究領域與聘任類別篩選，篩選條件會保留在網址中，方便分享。按「加入比較」後，頁面底部會出現比較列，可並排比較多位教師。",
    "REQUIRED_NOTE": "必修科目依入學年度而定，入學後以該年度的規定為準。以下每週從臺大教務處的必修科目查詢系統更新，課名連到最近一次開課的課程大綱。",
    "GRAD_REQUIRED_NOTE": "碩士班與博士班依組別有不同的必修與群組規定，入學後以入學年度的規定為準。群組欄位相同的課程屬於同一個選修群組，須依群組規定擇定科目。資料每週從臺大教務處更新。",
    "RULES_NOTE": "大學部畢業學分為 128 學分，由必修科目、通識課程與選修課程組成；碩士班與博士班依一般組、臨床組有不同的應修學分。詳細規定請見以下官方頁面全文。",
    "COURSES_NOTE": "依每位教師官方頁面的「教授課程」整理，可依課名、教師或領域搜尋；每學期實際開課見下方「本學期開課」。",
    "OFFERINGS_NOTE": "心理學系與心理學研究所本學期開設的課程，每週自動從臺大課程查詢更新；點選課名可看課程大綱。選課規定與名額以臺大課程網為準。",
    "RES_LEDE": "{n} 筆表單、法規、獎學金與修業相關資訊，可依分類與適用對象篩選；另列出近期的截止日與演講。",
    "CORRECT_NOTE": "本站每筆資料附官方來源與抓取日期；若與官方網站不一致，以官方網站為準。發現錯誤或需要移除內容時，請透過 GitHub 專案（chunyunglo/ntu-psych-atlas）提出，並附上頁面網址與正確資訊。",
    "RA_NOTE": "擔任研究助理有兩種途徑：留意最新消息中的徵才公告，或依研究興趣瀏覽實驗室與教師後主動聯繫。聯繫前建議先閱讀該實驗室的研究主題與近期發表。",
}}

JS_T: dict[str, dict[str, str]] = {"zh": {}}


def _load() -> None:
    """Per-language tables live in atlas/locales/<code>.json."""
    import json
    from pathlib import Path
    d = Path(__file__).with_name("locales")
    for code, _, _ in ALL_LANGS[1:]:
        f = d / f"{code}.json"
        if f.exists():
            data = json.loads(f.read_text(encoding="utf-8"))
            JS_T[code] = data.pop("_js", {})
            TR[code] = data


_load()
LANGS = [x for x in ALL_LANGS if x[0] == "zh" or TR.get(x[0])]
