# 台大心理地圖（非官方）

註明非官方、學生自製的台大心理系資訊整理網站。官方網站
（psy.ntu.edu.tw）有的功能這裡全有——最新消息、演講、榮譽榜、招生、
師資、研究領域、FAQ、聯絡——官方沒有的做更好：可搜尋篩選的師資地圖、
依學期整理的課程資料庫、全站搜尋、每筆資料的來源與更新日期。
SEO 目標是在長尾查詢（老師、實驗室、課程、臨床組、心理計量、
計算心理學）排在官網前面；不複製官方全文，只做整理分類與來源連結。

## 設計決策

- **不用模型**：全部規則解析（Python 標準函式庫，零重依賴）。
  每個欄位都可追溯到官方公開頁面，沒有幻覺風險。
- **禮貌爬取**：User-Agent 標明非官方專案與聯絡方式、請求間隔 2 秒、
  尊重 robots.txt、本地快取、hash 差異偵測（沒變的頁面不重複處理）。
- **非官方標示**：每頁頂部明示非官方並連回官方網站；結構化資料
  （WebSite/Organization/Person/FAQPage）同樣明示非官方學生專案。

## 架構

```
atlas/
  parsers.py   官方頁面解析器（消息/演講/榮譽/師資/領域/FAQ/課程）
  crawler.py   禮貌爬蟲 + 差異偵測 + JSON 資料合併
  build.py     靜態站產生器（SEO meta/OG/JSON-LD/sitemap/robots）
data/
  sample.json  2026-12-13 官方快照（離線建置驗證用）
  atlas.json   爬蟲產生的正式資料（首次爬取後出現）
tests/         fixture HTML 離線測試
dist/          建置輸出（Cloudflare Pages 部署目錄）
wrangler.toml  Cloudflare Pages 設定
.github/workflows/update.yml  定時爬取＋建置（部署步驟待連接後啟用）
```

官方頁面結構（2026-12-13 實查）：系網為 Joomla，列表頁是
「日期 → 標題連結 → 內文」；演講標題內含民國日期；課程網詳情頁
欄位標籤清楚（課號/學分/必選修/課程概述），但系所課程列表頁是
JS 載入——爬蟲若在 HTML 抓不到課程詳情連結會明說並跳過，
不猜未公開 API。正式上線前需確認課程列表的取得方式
（例如課程網公開搜尋頁的伺服器渲染版本或校方開放資料）。

## 如何跑

```bash
# 離線測試（fixture，不連網）
python -m unittest discover -s tests -v

# 用 sample 快照建置驗證
python -m atlas.build --data data/sample.json --out dist

# 爬官方公開來源（禮貌模式）
python -m atlas.crawler daily                 # 消息/演講/榮譽
python -m atlas.crawler faculty               # 師資/領域/FAQ
python -m atlas.crawler courses --semesters 114-2
python -m atlas.crawler all --semesters 114-2

# 用爬到的資料建置
python -m atlas.build --data data/atlas.json --out dist
```

## 定時更新

選 **GitHub Actions** 而非 Workers Cron：爬蟲與產生器是 Python，
Actions 有完整 Python 環境、免費額度足夠，且資料變更會進 git 歷史
可稽核；Workers 需把解析器改寫成 JS 或外接 Python 主機。
排程：消息每日、課程每週（學期初可手動 workflow_dispatch 密集跑）、
師資每月。見 `.github/workflows/update.yml`。

## 部署到 Cloudflare（尚未連接）

1. 連接 Cloudflare 帳號（在 Muse 連接器或 Cloudflare 後台授權）。
2. 建立 Pages 專案 `ntu-psych-atlas`，或執行
   `npx wrangler pages deploy dist --project-name ntu-psych-atlas`。
3. 在 GitHub repo 設定 `CLOUDFLARE_API_TOKEN`、`CLOUDFLARE_ACCOUNT_ID`
   secrets，並取消 workflow 中 deploy 步驟的註解。
4. 綁自訂網域（可選），並把 `atlas/build.py` 的 `DEFAULT_BASE`
   改為正式網域，重新建置讓 canonical/sitemap 正確。

## 資料來源與非官方聲明

來源僅限公開官方頁面：psy.ntu.edu.tw（消息、演講、榮譽、師資、
研究領域、FAQ）與 course.ntu.edu.tw（系所代碼 2070 課程）。
本站與國立臺灣大學心理學系無隸屬關係；正式資訊以官方網站為準。
每筆資料附來源 URL 與抓取日期；更正或移除請求見網站「聯絡與更正」頁。

## 維護方式

- 官方改版導致解析失敗：更新 `tests/fixtures/` 對應 fixture，
  修 `atlas/parsers.py`，測試全綠再上線。
- 新學期：workflow_dispatch 指定新學期跑 courses。
- SEO：上線後提交 sitemap 到 Google Search Console，追蹤長尾查詢排名。

## 排程與部署（2026-12-13 決定）

定時爬取用 **GitHub Actions 直接跑 Python 爬蟲**，不用 Cloudflare
Workers Cron 觸發 workflow_dispatch——後者多一套系統、還要多維護一個
GitHub token secret；Actions 一套就同時有 cron、Python 環境與資料變更
的 git 歷史，維護最簡單。

排程（Asia/Taipei）：
- 每日 06:17：最新消息／演講／榮譽 + 歷史回溯一批（10 頁/欄目，增量續跑）
- 每週二 06:23：師資名單、師資詳細頁、全欄目、課程檢查
- 資料有變化時自動 commit 回 repo 並重新建置

部署：workflow 的 Cloudflare Pages 部署步驟只在 repo secrets
`CLOUDFLARE_API_TOKEN` 與 `CLOUDFLARE_ACCOUNT_ID` 存在時執行；
不存在時乾淨跳過、workflow 不失敗。之後到 GitHub repo
Settings → Secrets and variables → Actions 設定這兩個 secrets，
即可啟用自動部署。在此之前網站由維護者直接部署到
https://ntu-psych-atlas.pages.dev 。

`dist/` 不入庫（建置產物，workflow 每次重建）；`.cache/` 不入庫。

## 2026-12-14 重新打造：任務導向 UX

使用者批評舊版「只是幫原本網站換個皮」。新版依 `DESIGN.md` 重建：
資訊架構改任務導向（我想讀心理系／找老師與實驗室／課程與路徑／
在學大學生／重要日期與表單／系上動態／關於這個系），首頁為
Apple 式大標題＋情境入口＋引導式選擇；消息／演講／榮譽／公告
逐筆爬詳細內容、每筆本站詳細頁；表單法規獎學金為可搜尋資源庫；
八條路徑（七大領域＋計算）含先修鏈、出路、相關演講與老師；
全站搜尋（`search-index.json`）、多維篩選、老師收藏比較
（localStorage＋可分享 URL）、截止倒數與行事曆。官方連結只作來源小字。
