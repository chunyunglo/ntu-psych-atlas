# 參與貢獻

台大心理地圖是非官方的學生專案，歡迎大家幫忙修正與補充。

## 回報錯誤或提出建議

- 每一頁頁尾都有「回報錯誤」連結，點了會開一則已帶入該頁網址的 issue。
- 也可以直接到 [Issues](https://github.com/chunyunglo/ntu-psych-atlas/issues/new/choose) 選「回報資料錯誤」或「建議新增或改進」。
- 已經有人回報過的問題，在該 issue 下留言補充即可。

## 修改程式或內容

1. Fork 這個 repo，在自己的分支上修改。
2. 本機確認：`python3 -m pytest -q`，以及 `python3 -m atlas.build --out dist` 建置後用瀏覽器檢查。
3. 送出 Pull Request，說明改了什麼、為什麼。維護者審核合併後，GitHub Actions 會自動部署。

## 請先知道

- 大部分內容由爬蟲每天或每週從臺大心理系與臺大各單位的公開網頁抓取（`atlas/crawler.py`），存在 `data/atlas.json`。**直接改 `data/atlas.json` 會在下次爬取時被覆蓋**；資料錯誤請開 issue，或修改爬蟲與解析邏輯（`atlas/parsers.py`、`atlas/nol.py`、`atlas/campus.py`）。
- 頁面由 `atlas/build.py` 產生；介面文字的英文翻譯在 `atlas/locales/en.json`，以中文原文為 key，新增介面文字時請一併補上英文。
- 設計原則寫在 `DESIGN.md`。外觀改動請在 PR 附桌機與手機截圖。
- 內容原則：每位老師曝光一致、策展文字不點名特定老師、教師排序依官網；用詞專業、完整句子；臺灣沒有「心理醫生」，請用「臨床心理師」「精神科醫師」等正式名稱。
