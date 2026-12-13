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
.github/workflows/update.yml  定時爬取＋測試＋建置＋部署（見下方「自動更新與部署」）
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
python -m atlas.crawler daily                 # 消息/演講/榮譽＋臺大校務資訊
python -m atlas.crawler campus                # 只抓臺大校務資訊（campus.html）
python -m atlas.crawler faculty               # 師資/領域/FAQ
python -m atlas.crawler section-pages         # 官網欄目全文/子頁面/行政人員表
python -m atlas.crawler courses --semesters 114-2
python -m atlas.crawler all --semesters 114-2

# 用爬到的資料建置
python -m atlas.build --data data/atlas.json --out dist
```

## 臺大校務資訊（`atlas/campus.py` → `campus.html`）

目標是不用進系網或學校網頁也能拿到需要的資訊，所以每日排程也抓
臺大層級的公開來源，整理成「臺大校務資訊」頁（截止日、可篩選的校園
公告、獎學金表、入口連結、各來源更新狀態）。

| 來源 | 抓法 | 備註 |
|---|---|---|
| 臺大校園公佈欄（學生／教職員／近期活動） | ann.cc.ntu.edu.tw RSS | |
| 理學院公告、最新消息 | science.ntu.edu.tw WordPress REST API | |
| 獎學金公告（學務處生輔組） | advisory.ntu.edu.tw 列表頁 1–3 頁 | |
| 臺大首頁活動與截止日 | www.ntu.edu.tw 首頁連結 | |
| 臺大焦點新聞 | www.ntu.edu.tw/spotlight | |
| 教務處行事曆、最新消息 | www.aca.ntu.edu.tw | 開發環境連不到，需看 Actions 結果 |

抓不到或不能抓的只放入口連結：課程網（robots.txt 禁止）、選課系統、
myNTU（需登入）、輔系雙主修與學程、轉系、招生專區等教務處頁面。
任一來源失敗時保留上次成功的資料，並在 Actions 摘要列出警告。

## 資料來源與非官方聲明

來源僅限公開官方頁面：psy.ntu.edu.tw（消息、演講、榮譽、師資、
研究領域、FAQ）與 course.ntu.edu.tw（系所代碼 2070 課程）。
本站與國立臺灣大學心理學系無隸屬關係；正式資訊以官方網站為準。
每筆資料附來源 URL 與抓取日期；更正或移除請求見網站「聯絡與更正」頁。

## 維護方式

- 官方改版導致解析失敗：更新 `tests/fixtures/` 對應 fixture，
  修 `atlas/parsers.py`，測試全綠再上線。
- 新學期：改 repo 變數 `COURSE_SEMESTERS`（見下方），或手動 Run workflow 選 `courses` 並填學期。
- SEO：上線後提交 sitemap 到 Google Search Console，追蹤長尾查詢排名。

## 自動更新與部署

### 為什麼用 GitHub Actions（2026-12-13 決定）

爬蟲與產生器都是 Python。直接用 GitHub Actions 跑，一套系統就同時有
cron、Python 環境，以及每次資料變更的 git 歷史，方便稽核。沒有採用
Cloudflare Workers Cron 觸發 `workflow_dispatch`，因為那樣要多維護一套
系統和一個 GitHub token secret。

### 什麼時候會跑（`.github/workflows/update.yml`）

| 觸發 | 時間（台北） | 做什麼 |
|---|---|---|
| 每日排程 | 每天 06:17 | 最新消息、演講、榮譽、系辦公告；臺大校務資訊（見下節）；歷史回溯一批（每欄目 10 頁，增量續跑）；逐筆詳細頁 |
| 每週排程 | 每週二 06:23 | 師資名單與詳細頁、全站欄目、欄目全文與子頁面（含行政人員表，`section-pages`）、詳細頁、課程 |
| 推到 main | 推送當下 | 不爬取，只跑測試、建置與部署，讓介面改動立刻上線（只改 `data/` 或 `.md` 時不觸發） |
| 手動 | 隨時 | Actions → crawl-build-deploy → Run workflow，選爬取群組與學期 |

每次執行的順序：爬取 → 離線測試 → 建置 `dist/` → 資料有變化就由
bot commit `data/atlas.json`、`data/crawl-state.json` 回 main → 部署。
測試或建置失敗時整個 job 停下，不會部署壞掉的版本。

### 錯誤處理

- **資料推回失敗**：例如執行期間有人推了新 commit。workflow 會 rebase 到
  最新 main 後重試，最多三次；仍失敗或 rebase 衝突時 job 直接報錯，
  不會把錯誤吞掉。
- **課程爬取**：課程網列表是 JS 載入，抓不到時爬蟲會印出說明並跳過。
  若真的出錯，該步驟標為失敗並在執行摘要顯示警告，但不擋住其他資料
  入庫與部署。
- **部署被跳過**：沒設 Cloudflare secrets 時，執行摘要會出現
  「Deploy skipped」警告。

### 需要在 GitHub 設定的東西

到 repo 的 Settings → Secrets and variables → Actions：

| 種類 | 名稱 | 用途 |
|---|---|---|
| Secret | `CLOUDFLARE_API_TOKEN` | Cloudflare API token，權限需含 Account → Cloudflare Pages → Edit |
| Secret | `CLOUDFLARE_ACCOUNT_ID` | Cloudflare 帳號 ID（Cloudflare 後台右側欄可找到） |
| Variable | `COURSE_SEMESTERS` | 每週要爬的學期，空白分隔，例如 `114-2 115-1`；沒設時用 workflow 內的預設值 |

兩個 secrets 都設好後才會自動部署到 Pages 專案 `ntu-psych-atlas`
（https://ntu-psych-atlas.pages.dev ）。

### 手動部署

本機有 Node.js 時：

```bash
python -m atlas.build --data data/atlas.json --out dist
npx wrangler pages deploy dist --project-name ntu-psych-atlas --branch main
```

`scripts/deploy*.py` 是建站初期在特定環境用的直接上傳腳本，依賴該環境的
Cloudflare CLI，其他機器請改用上面的 wrangler 指令或 workflow。

### 自訂網域（可選）

綁定自訂網域後，把 `atlas/build.py` 的 `DEFAULT_BASE` 改成正式網域並重新
建置，canonical 與 sitemap 才會正確。

## 2026-12-14 重新打造：任務導向 UX

使用者批評舊版「只是幫原本網站換個皮」。新版依 `DESIGN.md` 重建：
資訊架構改任務導向（我想讀心理系／找老師與實驗室／課程與路徑／
在學大學生／重要日期與表單／系上動態／關於這個系），首頁為
Apple 式大標題＋情境入口＋引導式選擇；消息／演講／榮譽／公告
逐筆爬詳細內容、每筆本站詳細頁；表單法規獎學金為可搜尋資源庫；
八條路徑（七大領域＋計算）含先修鏈、出路、相關演講與老師；
全站搜尋（`search-index.json`）、多維篩選、老師收藏比較
（localStorage＋可分享 URL）、截止倒數與行事曆。官方連結只作來源小字。
