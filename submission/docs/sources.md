# Source access check

Checked: 2026-11-27. Markets: Japan, South Korea and Taiwan, then Hong Kong, Mongolia and mainland China. ALIO (South Korea) was checked on 2026-11-28 UTC, and three official listing pages (KR-5, KR-7 and JP-5) were read later that day.

## Rule applied

A source is excluded if its terms on automated access are missing or unclear, or if it blocks AI training crawlers. Excluded sources are listed for review. This is a project rule, not legal advice.

**Interpretation approved by the project lead on 2026-11-27:** an official open data feed offered as a machine-readable download under an open-use licence is clear enough, even if the terms do not use the word automation. This covers the Hong Kong feed and the sampled Taiwan feeds. It does not lift any other exclusion.

**Decisions by the project lead on 2026-11-28, for ALIO (KR-5) only:**

1. The bid page's CSV button counts as an official download under the interpretation above. A government listing read later supports this (see KR-5, official listing).
2. **Withdrawn later the same day.** An earlier decision allowed `findBidList.json` and `findBidDtl.json`, two requests the website itself makes, for selected tenders. No documentation for them was seen, so this relaxed the strict rule. The project lead then asked for a clean method and chose the listed CSV only. **The agent uses neither request.** The one-record check under KR-5 stays here as a record of what was done. **Allowed again on 2026-11-29** for selected tenders only (GO and REVIEW), to find each tender's buyer link and document names; see "Buyer documents" below.

These decisions lift no other exclusion. `robots.txt` and the AI opt-out file are to be checked on every run.

**Sources chosen by the project lead on 2026-11-28:** South Korea (KR-5, listed CSV only) and Hong Kong (HK-1). Using two differently shaped sources is meant to test that more countries can be added.

Translations below are **machine translations**. The original-language text is the evidence.

## Summary

| ID | Market | Source | Result |
|---|---|---|---|
| KR-1 | South Korea | Public Data Portal: PPS bid notice API | **Terms allow use. Needs a service key we do not have. For review** |
| KR-2 | South Korea | KONEPS website (`g2b.go.kr`) | Excluded: not served to our client |
| KR-3 | South Korea | KEPCO e-procurement (`srm.kepco.net`) | Not reached: maintenance |
| KR-4 | South Korea | KEPCO data site (`bigdata.kepco.co.kr`) | Not reached: timeout |
| KR-5 | South Korea | ALIO public institution bid notices (`alio.go.kr`) | **Chosen: listed CSV only. 22 open titles matched core equipment terms** |
| KR-6 | South Korea | ALIO open data host (`opendata.alio.go.kr`) | Not reached: no rules file found |
| KR-7 | South Korea | National bid notice standard data (`data.go.kr`) | Official API, unrestricted use. Needs a use application. **For review** |
| JP-1 | Japan | Public demand portal (`kkj.go.jp`) | Excluded: `robots.txt` blocks all |
| JP-2 | Japan | Procurement portal (`p-portal.go.jp`) | Excluded for now: automation unclear. **For review** |
| JP-3 | Japan | JETRO (`jetro.go.jp`) | Excluded: reuse needs permission |
| TW-1 | Taiwan | Government e-Procurement (`web.pcc.gov.tw`) | Not reached: request blocked |
| TW-2 | Taiwan | Taipower (`taipower.com.tw`) | Not reached: request blocked |
| TW-3 | Taiwan | Open data catalogue and agency feeds (`data.gov.tw`) | No suitable general feed found. Two sampled feeds pass, with 10 open notices |
| JP-4 | Japan | e-Gov open data catalogue (`data.e-gov.go.jp`) | API open to anyone. No current tender feed identified |
| JP-5 | Japan | Digital Agency procurement information API (e-Gov API catalogue) | Listed officially. API host not checked. **For review** |
| HK-1 | Hong Kong | Government Logistics Department tender feed (`data.gov.hk`) | **Chosen. Passes. 47 open tenders. None matched the equipment keywords** |
| HK-2 | Hong Kong | Architectural Services Department tender notices | Passes. Works notices, invalid JSON, 4 dated today or later |
| HK-3 | Hong Kong | Digital Policy Office open tenders | Passes. 2 notices, both also in HK-1 by title |
| HK-4 | Hong Kong | Monetary Authority tender invitations | Passes. No closing date in the feed |
| HK-5 | Hong Kong | Science and Technology Parks tender notices | Passes. No closing date in the feed |
| MN-1 | Mongolia | State procurement sites (`tender.gov.mn`) | Excluded: AI training crawlers blocked. **For review** |
| MN-2 | Mongolia | Procurement open data host (`opendata.tender.gov.mn`) | Not reached: name did not resolve |
| CN-1 | Mainland China | China Government Procurement (`ccgp.gov.cn`) | Not reached: request refused |
| CN-2 | Mainland China | Tendering public service platform (`cebpubservice.com`) | Excluded: automated agent blocked |
| CN-3 | Mainland China | National public resources platform (`ggzy.gov.cn`) | Excluded: no terms on automation found |

**Current position:** the chosen sources are KR-5 and HK-1. KR-5 listed 22 notices with core equipment terms in their titles, among 3,109 unique notices ending after 29 November, as the program counts them (see KR-5). A title match is not a confirmed fit. Its CSV has no link to an individual notice, no specification and no closing time. HK-1 supplied 47 open tenders on 27 November, and none matched its equipment keywords. Volume and keyword fit were checked only for KR-5, HK-1 and the Taiwan agency feeds. Language coverage has not been assessed. The Taipower site and KEPCO's own sites are utility sources. Their terms were not read.

## Review list

| ID | Open question |
|---|---|
| KR-1 | The project has no portal login. It is not known whether the team rerunning the agent has one. |
| KR-5 | The CSV has no link to individual notices. Whether a search address on ALIO's own page can serve as one is untested. |
| KR-7 | The project has no portal account. The output fields, including any notice link, were not seen. |
| JP-5 | The API's host, terms, access requirements and fields have not been checked. |
| JP-2 | Content reuse is allowed with conditions, but automated access is unclear. |
| JP-1 | The government API catalogue offers the API for automated retrieval, while the API's own host disallows all crawlers. |
| MN-1 | AI training crawlers are blocked, which the rule excludes. |

## South Korea

### KR-1: PPS bid notice API (조달청_나라장터 입찰공고정보서비스)

Page: <https://www.data.go.kr/data/15129394/openapi.do>

| Fact | Original text | Machine translation |
|---|---|---|
| Interface | `REST`, `JSON+XML` | |
| Cost | `무료` | Free |
| Scope of use | `이용허락범위 제한 없음` | No restriction on scope of permitted use |
| Approval | `자동승인` (development and operation stages) | Automatic approval |
| Quota | `개발계정 : 1,000` | Development account: 1,000 |
| Update cycle | `실시간` | Real time |
| Query window, changed 26.11.10 | `(기존) 1개월` / `(변경) 7일` | Before: 1 month / now: 7 days |

- The quota line gives no unit. The page's error list refers to a daily call limit.
- The API needs a service key issued by the portal.
- The portal's `robots.txt` (<https://www.data.go.kr/robots.txt>) has rules for `Googlebot` only.
- The portal policy page (<https://www.data.go.kr/ugs/selectPortalPolicyView.do>) was searched for automation and AI terms, and its usage limit clauses were read. No ban on API use was found. It was not reviewed in full.
- No call to the API has been made.

**Registration barrier.** The sign-up page (<https://auth.data.go.kr/sso/common-signup>) lists these account types and includes an identity verification step (`본인인증`):

| Original text | Machine translation |
|---|---|
| `만 14세 이상 내국인` | Korean nationals aged 14 or over |
| `만 14세 미만 내국인` | Korean nationals under 14 |
| `국세청에 등록된 사업자` | Businesses registered with the National Tax Service |

No sign-up link for foreigners was found on the English home page (<https://www.data.go.kr/en/index.do>). This does not prove that no route exists. Anyone rerunning the agent would also need access to a key.

Order of checks: the sign-up link redirected to `auth.data.go.kr`, and the page was fetched before that host's `robots.txt` was checked. The later check returned HTTP 404.

### KR-2: KONEPS website

<https://www.g2b.go.kr/> returned a browser notice to our client: `크롬, 엣지 브라우저로 접근 부탁 드립니다.` (Machine translation: Please access with Chrome or Edge.) Its `robots.txt` has rules for `Googlebot` only. We did not imitate a browser. Terms were not read.

### KR-3 and KR-4: KEPCO

- <https://srm.kepco.net/robots.txt> returned a maintenance page: `점검시간 2026.11.27(금) 18:00 ~ 2026.11.30(월) 08:00` (Machine translation: Maintenance from Fri 27 Nov 2026 18:00 to Mon 30 Nov 08:00.) No time zone was seen in the text reviewed.
- <https://bigdata.kepco.co.kr/robots.txt> timed out after 25 seconds, on one attempt.

### KR-5: ALIO bid notices

ALIO (`공공기관 경영정보 공개시스템`; machine translation: public institution management information disclosure system) lists bid notices among public institutions' disclosures. Checked 2026-11-28 from 17:30 to 17:59 UTC, which was 29 November in Korea.

- Bid notice page: <https://www.alio.go.kr/occasional/bidList.do>
- Copyright policy: <https://www.alio.go.kr/notice/copyright.do>
- Usage guide: <https://www.alio.go.kr/notice/serviceGuide.do>

#### Access signals

- `robots.txt` has `User-agent: *` and `Allow: /`, plus a comment line. No AI crawler name or `Content-Signal` was found in it.
- `tdmrep.json` returned HTTP 404.
- The project's header check recognised no opt-out signal in the saved responses. The copyright, bid, detail and guide pages have a `robots` meta tag with the value `all`. No `noai` was found on them.

#### Terms

Copyright policy:

> 저작권법 제24조의2(공공저작물의 자유이용)에 따라 알리오에서 제공하는 자료 중에서 알리오가 저작재산권의 전부를 보유한 저작물의 경우에는 별도의 이용허락 없이 자유이용이 가능합니다.

Machine translation: Under Article 24-2 of the Copyright Act (free use of public works), among the materials ALIO provides, works for which ALIO holds all economic rights may be used freely without separate permission.

> 공공데이터법 제1조, 제3조에 근거하여 알리오에서 제공하는 공공데이터는 누구나 이용가능하고, 영리 목적의 이용을 포함한 자유로운 활용이 보장됩니다.

Machine translation: Under Articles 1 and 3 of the Public Data Act, anyone may use the public data ALIO provides, and free use, including for commercial purposes, is guaranteed.

> 단, 정보공개법 제9조의 비공개대상정보와 저작권법 및 그 밖의 다른 법령에서 보호하고 있는 제3자의 권리가 포함된 것으로 해당 법령에 따른 정당한 이용허락을 받지 아니한 정보는 제공 대상에서 제외됩니다. (공공데이터법 제17조)

Machine translation: However, information exempt from disclosure under Article 9 of the Information Disclosure Act, and information containing third-party rights protected by the Copyright Act or other laws without due permission under those laws, is excluded from what is provided. (Public Data Act, Article 17)

- The policy does not name bid notices or attachments, and says nothing about automated access or AI use.
- No KOGL (`공공누리`) mention was found in the saved text responses.
- **Project judgment:** the bid page offers CSV data that it says it provides (`제공되는 CSV 데이터`), so the project treats the bid list as public data that ALIO provides. This does not extend to attachment files.

Usage guide:

- The page text is navigation help. Its content is in four images, which explain how to browse disclosures and statistics. All four were viewed. The instruction captions were legible; not all small text inside the screenshots was.
- No rule on automated access, request rates or reuse was found.
- The one limit seen is in the fourth image, on combined statistics searches: `기관 수와의 곱이 1,800이 넘지 않아야` (machine translation: the product with the number of institutions must not exceed 1,800). This text was read from the image. It concerns the statistics screen.
- The privacy policy page was not read.

#### Official listing on the national open data portal

Page: <https://www.data.go.kr/data/3034231/fileData.do>, read 2026-11-28.

| Field | Original text | Machine translation |
|---|---|---|
| Name | `재정경제부_공공기관 입찰정보_20250825` | Ministry of Finance and Economy: public institution bid information |
| Delivery | `기관자체에서 다운로드(제공데이터URL기재)` | Download from the organisation itself (data address given) |
| Address | `http://www.alio.go.kr/occasional/bidList.do` | |
| Update cycle | `수시 (자동 갱신)` | As needed (automatic update) |
| Cost | `무료` | Free |
| Scope of use | `이용허락범위 제한 없음` | No restriction on scope of permitted use |

> 제공되는 데이터는 오늘을 기준으로 최근 한 달간의 입찰 현황을 담고 있어 최신성을 유지하고 있으며, 정기적으로 갱신됩니다.

Machine translation: The data covers bids from the most recent month as of today, so it stays current, and it is updated regularly.

- The description names the same four items as the CSV's columns: `입찰의 제목, 주관 기관명, 입찰 종료일, 등록일` (bid title, organising institution, bid end date, registration date).
- It gives a web page, not a file address or an API. It does not describe the request the CSV button sends, and does not mention automation.
- It gives the file extension as `HWP` and the total number of rows as 1. Neither matches the downloaded CSV. The reason is not known.
- It was registered on 2020-04-14 and last changed on 2025-08-25. It gives the address with `http`; the project used `https`.
- **Project judgment:** this listing supports treating the CSV button as the official download.

#### CSV download

- The bid page has a `CSV 다운로드` (CSV download) button and the note `*제공되는 CSV 데이터는 오늘기준 한달치 데이터입니다.` (Machine translation: The CSV data provided covers one month as of today.)
- The button sends `POST /occasional/downExcelBidList.json`. The project sent the same search settings as JSON, `{"type": "title", "word": "", "pageNo": 1, "area": ""}`, with its generic client name, no cookies and redirects not followed. No login, key or token field was seen. Three of the page's scripts were read to reproduce the button.
- Fetched once at 17:40:31 UTC: `text/csv;charset=MS949`, 1,013,496 bytes. The file name in the response header decodes to `입찰공고목록_2026-11-29.csv`.
- The response's `Date` header was 17:39:55 UTC and the download was complete at 17:40:31, about 37 seconds later. The program therefore waits up to 90 seconds for this request, against 30 for others.
- Columns: `제목` (title), `기관명` (institution), `입찰종료일` (bid end date) and `등록일` (registration date). There is no column for a link, notice ID, description, specification, closing time or status.
- The file decodes as cp949 without errors. It contains 20 `?` characters; their cause is not established.

| Measure | Result |
|---|---|
| Data rows | 11,044 |
| Registration dates | 2026.10.29 to 2026.11.28 |
| End date written as `yyyy.mm.dd` / `yyyymmdd` / `yyyy-mm-dd` / blank | 9,407 / 961 / 206 / 470 |
| End date before 29 November | 7,282 rows |
| End date 29 November, time unknown | 1 row |
| End date after 29 November | 3,291 rows; 3,110 unique by title, institution and end date |
| Institutions among those | 236 |
| Rows among those from `한국전력공사` (KEPCO) | 488 |

#### How the program reads the file

The program requests only the CSV download, after the `robots.txt` and `tdmrep.json` checks. It sends no cookies and does not follow a redirect of this request.

- Spaces at the ends of each value are removed. Everything else, including quote marks, is copied as written. A blank end date arrives as a single space and is recorded as not given.
- Run on the saved copy as of its download time, the program read 11,044 rows with none invalid. It counted 3,109 unique open notices and selected all 64 with a term match: 22 with a core term and 42 with only a broader term. One more core match had no end date and was listed for a manual check. On 28 November the project lead removed the earlier limit of 20. The first 20 tenders in the order are the ones that limit had selected.
- The first count of 3,110, in the table above, kept spaces at the ends of titles. One open pair, and two closed pairs, differ only by a trailing space in the title and are now merged. All row positions are kept.

#### How a tender is traced

- Each run saves the exact file as `kr-alio/bid-list.csv` in its run folder. `kr-alio/fetch.json` records what was posted, the time, the SHA-256 and the access checks. `selection.json` repeats the SHA-256.
- A position of N is the Nth row below the header: line N + 1 of the saved file, read as cp949. Rejected rows are counted.
- `feed_link` is the download address followed by `#record-N`. It is this project's own label and is not expected to open that row.
- The notice link is ALIO's list page, not a page for one notice.
- The file covers a rolling month, so a later download differs. The saved copy is the proof.

#### Keyword matches

Titles of the 3,110 were searched.

- Core terms: `배전반`, `분전반`, `개폐장치`, `스위치기어`, `큐비클`, `저압반`, `고압반`, `전력감시`, `전력 감시`, `전력모니터링`, `전력 모니터링`, `전력관리시스템`.
- Broader terms: `수배전`, `수전설비`, `배전설비`, `개폐기`, `차단기`, `전동기제어반`, `MCC`, `에너지관리시스템`, `BEMS`, `전력량계`.
- 22 matched a core term: `배전반` 13, `분전반` 7 and `개폐장치` 4. A title can contain more than one. None matched a core power monitoring term.
- 42 more matched only a broader term. 33 of those are KEPCO titles containing `부하개폐기` (machine translation: load-break switch). Whether they are in scope is not decided.

The last column is **a project judgment from titles only**. It was not checked against notices or documents. The two `한국산업단지공단` rows look like the same notice.

| End date | Institution | Title as in the CSV | Reading |
|---|---|---|---|
| 2026-12-01 | 한국수력원자력(주) | `[Y26S215000]한빛본부 사옥 1발폐수처리시설 수배전반 교체공사` | Works contract |
| 2026-12-01 | 한국전력공사 | `[G012606141]디지털 소내배전반_AC PL-MA1_154KV 등 6면 (동면SS)` | Unclear |
| 2026-12-01 | 한국전력공사 | `[G012606388](재공고) 보호배전반_SHUNT REACTOR용_345/154/23KV 1면 (서서울2SS) - 지역제한` | Not a fit: protection panel |
| 2026-12-01 | 한국철도공사 | `[기술자 제한]문산차량기지 종합관리동 등 4개소 배전반 설치도 책임감리 용역` | Not a fit: supervision service |
| 2026-12-01 | 한국철도공사 | `재공고_총액_적격)KTX차량출입문개폐장치 승강문장치용회전모터 수리키트 1점_수단` | Not a fit: train door item |
| 2026-12-01 | 한국토지주택공사 | `(사회적협동조합)울산다운2 공공주택지구 공원등 전기공사 3공구 지급자재(분전반) 제작 및 납품` | Direct purchase |
| 2026-12-02 | 국립중앙의료원 | `국립중앙의료원 및 중앙감염병병원 건립공사 관급자재(폐쇄형배전반) 계약 요청` | Direct purchase |
| 2026-12-02 | 한국산업단지공단 | `창원 제3아파트형공장 노후 배전반 및 분전반 교체 공사` | Works contract |
| 2026-12-02 | 한국산업단지공단 | `창원제3아파트형공장 노후 배전반 및 분전반 교체 공사` | Works contract |
| 2026-12-02 | 한국전력공사 | `[G012606471]보호배전반_154KV SH.C BANK 보호용_154KV 2면 (신화순SS) - 지역제한` | Not a fit: protection panel |
| 2026-12-02 | 한국토지주택공사 | `완주삼봉 S-1BL 및 익산송학 아파트 전기공사 폐쇄형배전반_ 전동기제어반 제작 및 설치` | Direct purchase |
| 2026-12-03 | 한국전력공사 | `[G012606094]신남원S/S FACTs 제어동 분전반 (19면)` | Direct purchase |
| 2026-12-04 | 한국철도공사 | `[기술자 제한]경의선 효창공원DS 외 3개소 고체절연배전반 개량 공사 책임감리용역` | Not a fit: supervision service |
| 2026-12-07 | 한국토지주택공사 | `평택고덕국제화계획지구 Aa-38BL 아파트 전기공사 15공구-분전반` | Direct purchase |
| 2026-12-08 | 한국전력공사 | `[E012608368]154kV 소룡S/S ESS 23kV 개폐장치 설치공사(전문)` | Works contract |
| 2026-12-08 | 한국전력공사 | `[G012606383]소내배전반_AC PT 단자함1_345KV_변전소용 등 3면 (서대구SS)` | Unclear |
| 2026-12-09 | 한국전력공사 | `[E012608280]345kV 신송도S/S 154/23kV 개폐장치 설치공사` | Works contract |
| 2026-12-10 | 한국전력공사 | `[G012606201]디지털 소내배전반_AC PL-MA1_154KV 등 5면 (동포항SS)` | Unclear |
| 2026-12-15 | 한국전력공사 | `[E012608343]345kV 신송도S/S 154/23kV 개폐장치 설치공사` | Works contract |
| 2026-12-15 | 한국전력공사 | `[G012606215]전등분전반_L-B_변전소 제어용_옥내_노출형 등 48면 (남양주SS)` | Direct purchase |
| 2026-12-16 | 한국전력공사 | `[G012606563]전등분전반_L-B_변전소 제어용_옥내_노출형 등 11면 (논공SS)` | Direct purchase |
| 2026-12-29 | 한국전력공사 | `[G012606470]디지털 소내배전반_AC PL-AC Main 등 9면 (나주SS)` | Unclear |

#### Links to individual notices

- The CSV has no link column.
- In the saved detail page, ALIO's own "return to list" function builds addresses of the form `bidList.do?type=title&word=...` to repeat a search. A report could build the same kind of address for a title that has a reference number, without the agent sending a request.
- **Untested.** It has not been confirmed that opening such an address shows the search result. It would be a search link built by this project, not a link to one notice. No method has been worked out for titles without a reference number.

#### One detail record

This check was made while the two requests were approved. That approval is withdrawn, and the agent uses neither request.

One notice was looked up on 28 November.

1. `findBidList.json?type=title&word=G012606215&pageNo=1&area=` returned one result, with `seq` 3595685.
2. `bidDtl.do?seq=3595685` (sent with the same search settings) is the detail page.
3. The page gets its values from `findBidDtl.json?seq=3595685`, which was requested once. This third request was not named when approval was asked. It is the data the page loads when opened. It was treated as part of opening the page and reported to the project lead, without waiting for a separate approval.

| Field | Value in `findBidDtl.json` |
|---|---|
| `pname` | `한국전력공사` |
| `rtitle` | `[G012606215]전등분전반,L-B,변전소 제어용,옥내,노출형 등 48면 (남양주SS)` |
| `bdate` | `2026.11.10` |
| `bidInfoEndDt` | `2026.12.15` (no time) |
| `content` | Empty |
| `refrUrl` (the page labels it `원문 URL`, original text URL) | `http://srm.kepco.net/print.do?id=66dbd16c-6c1e-4916-a425-5df8be26b0f6&documentType=ProductBidAnnouncementSPPrint&groupCode=PrintDocumentType&standardDate=2026-11-10` |
| `fileList` | Five attachments on `srm.kepco.net` |

Attachment names, as listed:

| Name | Machine translation (summary) |
|---|---|
| `3._구매규격_기전설비제어_분전반[GS-6110-0281]_수정20261106.hwp` | purchase specification, distribution boards, revised 20261106 |
| `변전기자재 규격입찰서 세부평가기준 개정 전문(배전반).hwp` | substation equipment, revised detailed criteria for specification bids (distribution boards) |
| `1._자재구매조건(남양주_분전반).hwp` | material purchase conditions (Namyangju, distribution boards) |
| `10._분전반_및_동력반_도면_1식.pdf` | distribution and power panel drawings, one set |
| `6._품질보증시방서.hwp` | quality assurance specification |

- Neither the original notice link nor any attachment was opened. `srm.kepco.net` was not rechecked after the maintenance notice under KR-3.
- **The CSV does not copy titles exactly.** For this notice it has underscores where the detail record has commas. Each quote must be checked against the saved response it came from.
- This is one record. Other notices may have no original link or attachments.

#### Requests and hashes

All requests to ALIO's two hosts during this check, in time order (UTC, 28 November). The raw responses are not part of this repository. A local copy is kept in `runs/alio-check-20261128/`, which Git ignores, so a clone does not include it. The hashes identify the files but cannot restore them.

| Time | Request | Status | SHA-256 of body |
|---|---|---|---|
| 17:30:39 | GET `www.alio.go.kr/robots.txt` | 200 | `2adb7e8413d71dddd8822e7b1729d7f5eda339300d8ca3ccd7ba8dadeaa0c68b` |
| 17:30:43 | GET `www.alio.go.kr/.well-known/tdmrep.json` | 404 | `220565173930e8472987a887f973c255cfdcac10b05e45933082642c8afbe65b` |
| 17:30:47 | GET `www.alio.go.kr/notice/copyright.do` | 200 | `ac28cd3d25e1f149c22cf8af12ed2229f221453da3f96e91a869f9e24e5a822d` |
| 17:38:27 | GET `www.alio.go.kr/occasional/bidList.do` | 200 | `ea6d92788d3974aa5254eb6315833c37c37c681a4f743ddf11a2815e9355d674` |
| 17:38:40 | GET `opendata.alio.go.kr/robots.txt` | 302 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| 17:38:49 | GET `opendata.alio.go.kr/new` | 302 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| 17:38:57 | GET `opendata.alio.go.kr/new/` | 302 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| 17:39:15 | GET `www.alio.go.kr/resources/js/page/portal/downloadUtils.js?v=202109131` | 200 | `56f77f42bc343903ecad7063fc317fa1b0fa14ee322d600798b770fa6bc76139` |
| 17:39:20 | GET `www.alio.go.kr/resources/js/page/portal/alioUtils.js?v=2026080603` | 200 | `481e09ee3f523a0e8d5cd97c2e1bd62ac58637d61b168942c17c5113ffe6bfec` |
| 17:39:29 | GET `www.alio.go.kr/resources/vue/app.js?v=20230811` | 200 | `febee24645d54105d76d8da091868c0b76b532985f97dc1f6d1fd3c125428e77` |
| 17:40:31 | POST `www.alio.go.kr/occasional/downExcelBidList.json` | 200 | `4bbefa4223fcade9215e304e9920610324405cb771a1f1cb36db9191f1a05dc1` |
| 17:45:17 | GET `www.alio.go.kr/occasional/findBidList.json?type=title&word=G012606215&pageNo=1&area=` | 200 | `45e3fa8b6b6b61f1b19a8588b41277dd90fef2369b045e7664841f3ca7de9311` |
| 17:45:25 | GET `www.alio.go.kr/occasional/bidDtl.do?seq=3595685&type=title&word=G012606215&pageNo=1` | 200 | `9b95e2b8c7addd403f26fea2e97c9d616411229f1c2e5a318860eab9474118d3` |
| 17:45:39 | GET `www.alio.go.kr/occasional/findBidDtl.json?seq=3595685` | 200 | `79b38d84b53fb3a1fa602cc4f87d7e0998832266479c6c6dd82671f6f4091b74` |
| 17:58:46 | GET `www.alio.go.kr/notice/serviceGuide.do` | 200 | `a7552748516c2e2e7094df119609a17ed729b0ae34b81c0b9a0f1fd86536258b` |
| 17:59:07 | GET `www.alio.go.kr/resources/portal/images/common/use_info_1.jpg` | 200 | `1a38e6308497fc668a3579414803419a85dcf2cb9af30ef5bf75063ea813ec02` |
| 17:59:12 | GET `www.alio.go.kr/resources/portal/images/common/use_info_2.jpg` | 200 | `805bcda991bbec1c4ca423d280904ff36a9cbd2ead897370c80cd44a9d3fa3db` |
| 17:59:14 | GET `www.alio.go.kr/resources/portal/images/common/use_info_3_1.jpg` | 200 | `8c0e8f77bec78ff7d58caf3f31e3ebf272d5ab57e9a8ed0088077c74350ebf00` |
| 17:59:18 | GET `www.alio.go.kr/resources/portal/images/common/use_info_3_2.jpg` | 200 | `a9702e8808e236e949f87b31483cd5417c9778ec01ae091270897ef7534fc9cc` |

### KR-6: ALIO open data host

ALIO's pages link to <https://opendata.alio.go.kr>.

| Request | Response |
|---|---|
| `/robots.txt` | HTTP 302 to `/new` |
| `/new` | HTTP 302 to `/new/` |
| `/new/` | HTTP 302 to `/new/main.do` |

The third redirect was not followed: by its address it leads to the site's main page. No rules file was found, so the opt-out file, terms and any API were not requested.

### KR-7: National bid notice standard data

Page: <https://www.data.go.kr/data/15023678/standard.do>, `전국입찰공고표준데이터`, read 2026-11-28. Provider: Public Procurement Service (`조달청`).

| Fact | Original text | Machine translation |
|---|---|---|
| Coverage | `국가(공공)기관, 지방자치단체에서 발주하는 입찰공고에 대한 정보` | Bid notices issued by national (public) bodies and local governments |
| API | `조달청_나라장터 공공데이터개방표준서비스` (REST, JSON+XML) | Public Procurement Service open data standard service |
| Cost and use | `무료`, `이용허락범위 제한 없음` | Free, no restriction on scope of permitted use |
| Approval | `자동승인` | Automatic approval |
| Development quota | `개발계정 : 10,000` | Development account: 10,000 |
| Query window, changed 26.11.10 | `(기존) 1개월 (변경) 7일` | Before: 1 month / now: 7 days |

- Access is through a use application (`활용신청`). No data download that works without an account was seen on the page. The download button seen is for a reference document, which was not requested.
- Output fields were not seen, so links to notices are unconfirmed.
- Sign-up by a foreigner is still unconfirmed (see KR-1).
- No sign-up was made and the API was not called.

## Japan

### JP-1: Public demand portal

<https://www.kkj.go.jp/robots.txt> returned:

```
User-agent: *
Disallow: /
```

Nothing else was requested from this site. Its API guide and terms have not been read.

The government's API catalogue, <https://api-catalog.e-gov.go.jp/info/ja/apicatalog/view/67>, lists this site's search API with the description `官公需に関する入札情報を自動的に取得できるAPI。` (Machine translation: An API that can automatically retrieve bidding information on public-sector demand.) The API guide it links to is on `kkj.go.jp` and was not requested.

**Conflict for review:** the catalogue presents the API for automated retrieval. `Disallow: /` covers every path on the API's host. The source stays excluded.

### JP-2: Procurement portal

Content rules: <https://www.p-portal.go.jp/pps-web-biz/resources/app/html/sitepolicy.html>

> 調達ポータル・政府電子調達（GEPS）で公開している情報（以下「本システムのコンテンツ」といいます。）は、どなたでも以下に従って、複製、公衆送信、翻訳・変形等の翻案等、自由に利用できます。商用利用も可能です。

Machine translation: Anyone may freely use information published on this system, including copying, public transmission, translation and adaptation, subject to the rules below. Commercial use is allowed.

The rules require attribution and a note when content has been edited. Some third-party content has separate conditions.

Terms of use (PDF): <https://www.p-portal.go.jp/pps-web-biz/resources/app/pdf/riyoukiyaku.pdf>

| Place | Original text | Machine translation |
|---|---|---|
| Preamble | `本システムを利用された方は、下記利用規約に同意したものとみなされます。` | Anyone who has used the system is deemed to agree to these terms. |
| Article 2(3) | `本システムを利用して入札・契約等手続を行う者をいう。` | "System user" means a person carrying out bidding or contract procedures through the system. |
| Article 7(1)(i) | `本システムを入札・契約等手続以外の目的で利用すること。` | (Prohibited:) using the system for purposes other than bidding or contract procedures. |

**Why it is unclear:** the content rules allow broad reuse, but no clause on automated access was found. Article 7 restricts purpose for a "system user". The preamble and the definition leave it uncertain whether that covers someone only reading public notices. The `robots.txt` request redirected to the portal top page, so no rules file was found.

### JP-3: JETRO

Terms: <https://www.jetro.go.jp/legal.html>

> お客様は、ジェトロの事前の許可なく、本ウェブサイトあるいはコンテンツを複製し、販売し、出版し、頒布し、変更を加え、表示することはできません。

Machine translation: Without JETRO's prior permission, you may not copy, sell, publish, distribute, modify or display this website or its content.

Its `robots.txt` does not block general crawlers. The report would reproduce and translate content, so the terms rule it out without permission.

Rechecked on 2 December 2026: requests for `robots.txt` and the terms page returned HTTP 403 ("Request blocked", from CloudFront). The terms could not be re-read, so the quote above is from 27 November.

### JP-4: e-Gov open data catalogue

The official metadata API guide, <https://data.e-gov.go.jp/data/api_guide>, says it provides `どなたでも自由に利用できるAPI`. (Machine translation: an API that anyone can use freely.) This covers catalogue metadata. It does not clear the sites that datasets link to.

| Search term | Matches | Retrieved |
|---|---|---|
| `入札公告` | 822 | 822 |
| `調達公告` | 950 | 950 |
| `公募公告` | 597 | 597 |
| `入札情報` | 2,358 | 1,000 |

- The results held 1,581 unique datasets. Most resources were HTML or PDF.
- A title filter for tender notices, excluding awards, contracts and results, matched 12 datasets with machine-readable files. Their titles point to older records, plans or meeting material. No current open-tender feed was identified.
- Only metadata was checked. No linked file or ministry page was requested. The search was not exhaustive.

### JP-5: Digital Agency procurement information API

Catalogue entry: <https://api-catalog.e-gov.go.jp/info/ja/apicatalog/view/42>, read 2026-11-28.

- Name: `調達情報等公開機能` (machine translation: procurement information publication function). Provider: `デジタル庁` (Digital Agency). Format: REST, CSV.
- Description: `統一資格者情報（CSV、XML）、及び調達情報（CSV）を提供するAPI` (machine translation: an API providing unified qualification holder information in CSV and XML, and procurement information in CSV).
- The API address given is <https://www.chotatujoho.geps.go.jp/va/com/information_m.html#20150326-2>. It is on a different host and was not requested. The end of the address looks like a 2015 date, so it may be old; this is a project reading.
- The entry shows no terms, access requirements or data fields.

### Requests for the three official pages

All requests made to read the pages for KR-5 (official listing), KR-7 and JP-5, in time order (UTC, 28 November). `robots.txt` on `api-catalog.e-gov.go.jp` returned HTTP 404; on `www.data.go.kr` it has rules for `Googlebot` only. Both opt-out files returned HTTP 404. The project's header check recognised no opt-out signal on the three pages. A local copy of the responses is kept in the Git-ignored `runs/official-check-20261128/`.

| Time | Request | Status | SHA-256 of body |
|---|---|---|---|
| 19:20:58 | GET `api-catalog.e-gov.go.jp/robots.txt` | 404 | `80c3fe2ae1062abf56456f52518bd670f9ec3917b7f85e152b347ac6b6faf880` |
| 19:20:59 | GET `www.data.go.kr/robots.txt` | 200 | `03f90cb10e1469c23d5a4e8fe367aa3d46d6b9b842c32c2231bbc064f3fff4e8` |
| 19:21:05 | GET `api-catalog.e-gov.go.jp/.well-known/tdmrep.json` | 404 | `80c3fe2ae1062abf56456f52518bd670f9ec3917b7f85e152b347ac6b6faf880` |
| 19:21:07 | GET `www.data.go.kr/.well-known/tdmrep.json` | 404 | `39a87726ce2483da509196dd8699b17ab8f78aead7d81b684524984b609c8b1c` |
| 19:21:16 | GET `api-catalog.e-gov.go.jp/info/ja/apicatalog/view/42` | 200 | `6478f5e8639bb458979979de3301751e4c873e2e6544dc3c7bfb6ce12c5e49a0` |
| 19:21:19 | GET `www.data.go.kr/data/3034231/fileData.do` | 200 | `6cc1bba83a192ab07bd19ce20a813698f6f51183559c7e214acff252754cf00b` |
| 19:21:37 | GET `www.data.go.kr/data/15023678/standard.do` | 200 | `632b53ab91f06d73446ea38aed176fa582ec2d087fdc181fdef89fa1104c9b33` |

## Taiwan

### TW-1 and TW-2: requests blocked

| Request | Response |
|---|---|
| <https://web.pcc.gov.tw/robots.txt> | HTTP 500, `Web Page Blocked!` |
| <https://www.taipower.com.tw/robots.txt> | HTTP 403, `Request blocked.` |

One request was made to each. We did not change our client identity or try another way in. Their rules and terms are unread. The cause of each block is unknown.

### TW-1 recheck, 2026-11-30

| Request | Response |
|---|---|
| <https://web.pcc.gov.tw/robots.txt> | HTTP 302 to `/pis`: no rules file (before: HTTP 500, `Web Page Blocked!`) |
| <https://data.gov.tw/robots.txt> | HTTP 500 error page: no rules file |

The portal's own statements were read:

- [安全保護聲明](https://web.pcc.gov.tw/pis/prac/declarationClient/security) (Security Protection Statement, updated 98/02/17):
  > 非經行政院公共工程委員會或各權利人之同意，使用者不得以任何形式利用 政府電子採購網上之內容，使其存在於任何出版物、網站、檢索系統或相類似之場所
  
  Machine translation: Without the consent of the Public Construction Commission or the rights holders, users may not use the content of the Government e-Procurement System in any form so that it exists in any publication, website, retrieval system or similar place.
  
  It also says: `依據電子採購作業辦法第八條：機關之電子招標文件，廠商不得任意重製、轉載或篡改。但經招標機關同意者，不在此限。` (Machine translation: Under Article 8 of the Regulations for Electronic Procurement, suppliers may not freely reproduce, republish or alter an agency's electronic tender documents, unless the procuring agency consents.)
- [著作權聲明](https://web.pcc.gov.tw/pis/prac/declarationClient/right) (Copyright Statement, updated 105/02/19): reproduction for personal or household non-profit use, and quotation "within a reasonable scope" for reporting, comment, teaching, research or other proper purposes with attribution.

**Result:** live notice pages and tender documents are **not used**. A daily tool is a retrieval system, so it needs PCC's consent. A draft request is in `docs/drafts/pcc-consent-request.md`.

#### PCC dataset downloads (招標資料)

<https://web.pcc.gov.tw/tps/tp/OpenData/showList> lists tender data files, one for each half month, from 2015 to 16–30 September 2026. The page states `授權方式: 政府資料開放授權條款-第1版` (Open Government Data License, version 1). It also says `每個月 5 號會產出 2 個月前的資料` (Machine translation: on the 5th of each month, data from two months earlier is produced). This falls under the approved interpretation (Rule applied).

- **Two files downloaded on 2026-11-30**, for 1–15 and 16–30 September 2026: 358 and 376 records. The files are saved with their SHA-256 in `runs/pcc-dataset-20261130` (Git-ignored).
- **Six fields:** `TENDER_SPDT`, `TENDER_ORG_NAME`, `TENDER_CASE_NO`, `TENDER_NAME`, `PROCUREMENT_TYPE`, `PROCUREMENT_ATTR`. There is no notice text, link, closing time or contact detail. `TENDER_SPDT` is read as the closing date. The file does not name it, but PCC's GPA dataset (172020) lists the same fields with `截標日期` (closing date) first, and every value falls after the file's period.
- **Why it is not a live source:** two months' delay, titles only, and fewer records than the portal shows. Why only these records are included is not stated.
- **Used as:** a test dataset of real Taiwan tenders (`--dataset`).

No other daily PCC tender notice dataset was found in the data.gov.tw catalogue (52,870 rows, 2026-11-30). Taipower publishes none.

### TW-3: open data

Licence: <https://data.gov.tw/license>

> 各機關所提供之開放資料，授權使用者不限目的、時間及地域、非專屬、不可撤回、免授權金進行利用

Machine translation: Open data provided by agencies is licensed for use without limits on purpose, time or territory, on a non-exclusive, irrevocable and royalty-free basis. The licence also requires attribution.

| Dataset | Original description | Machine translation | Why it does not fit |
|---|---|---|---|
| [6574](https://data.gov.tw/api/v2/rest/dataset/6574) | `提供當年度各機關擬預定公告招標且尚未傳輸招標公告之採購案件清單。` | Procurements planned for this year whose tender notices have not yet been sent. | Not open tenders |
| [6573](https://data.gov.tw/api/v2/rest/dataset/6573) | `提供等標期內優先採購身心障礙福利機構產品或勞務之招標公告資訊。` | Open notices for priority purchasing from disability welfare organisations. | Narrow category outside our purpose |

Both download links point to `web.pcc.gov.tw`. Neither file was requested.

#### Full catalogue search

The platform's machine-access page, <https://data.gov.tw/m2m>, states the aim `達成系統自動介接(Machine To Machine,M2M)之目標` (Machine translation: to achieve automated machine-to-machine connection) and lists the full catalogue at <https://data.gov.tw/datasets/export/csv>. The copy retrieved had 52,862 rows. A keyword filter on titles and descriptions found 107 tendering matches, 100 after removing some award, planning, lease and sale titles. Many of the 100 were still unrelated or old. No daily general tender notice dataset was identified.

Related datasets that download from the blocked portal (none requested):

| Dataset | Title | Machine translation | Limit |
|---|---|---|---|
| 172020 | `近半年GPA招標資料集` | GPA tender data, last half year | GPA subset, updated monthly |
| 7261 | `公開徵求公告` | Public requests for information | Before tendering |
| 7260 | `公開閱覽公告` | Public review notices | Before tendering |

#### Agency feeds sampled

A download listed on `data.gov.tw` under the Open Government Data License, together with the M2M page, was treated as clear enough to sample. The interpretation was approved afterwards (see Rule applied). Agency website terms were not read separately.

A notice counts as open if its deadline date is 2026-11-27 or later. Deadline times were not compared. Titles were searched for these terms: `配電盤`, `配電箱`, `分電盤`, `分電箱`, `開關箱`, `開關盤`, `開關櫃`, `開關設備`, `高低壓`, `低壓盤`, `高壓盤`, `盤體`, `電力監控`, `電能監控`, `電力監視`, `智慧電表`, `高低壓電`, `受電`, `變電`. A title search can miss equipment named only in documents.

| Dataset | Publisher | Result | Open | Open with keyword in title |
|---|---|---|---|---|
| 10193 | Taiwan International Ports Corporation | 8 records. Deadlines were read from notice text by pattern; 7 found | 6 | 0 |
| 42218 | Yilan County environment bureau | 1,128 records | 4 | 0 |
| 17298 | Land consolidation office | One record: `目前無相關資料。` (No data at present.) | 0 | 0 |
| 98158 | National Center for Traditional Arts | 1,327 records, no deadline field | Unknown | Unknown |
| 42770 | Bureau of Labor Insurance | Excluded, see below | Not used | Not used |

The two feeds with confirmed open notices total 10. This is below 20, and no title matched. Hosts for datasets 16370 and 178031 timed out. Other catalogue matches were not sampled.

**Process error, dataset 42770:** `https://apiservice.mol.gov.tw/robots.txt` returned HTTP 200 with a `Request Rejected` page. The feed on that host was downloaded in the same command that displayed this response, before it was assessed. It should not have been downloaded, given how the TW-1 block was treated. The source is excluded and its data is not used.

## Hong Kong

### HK-1: Government Logistics Department tender feed

- Listing: <https://data.gov.hk/en-data/dataset/hk-gld-gldetb-gldetb-tendernotice>
- Data file: <https://pcms2.gld.gov.hk/iportal/TenderNotice.xml>
- Field definitions: <https://www.gld.gov.hk/datagovhk/procurement/gldetb_datadict/ETB_TenderNotice_dataspec_eng.PDF>
  - `RevClosingDateIndicator`: `Tender closing date is revised` (`Y – Yes, N – No`)
  - `NewAddendumIndicator`: `Addendum is issued within one week` (`Y – Yes, N – No`)
- Open tenders issued through the department's e-Tender Box. Stated update frequency: `Daily at 12:05am, 12:05pm, 2:00pm and as necessary`.
- `robots.txt` and `tdmrep.json` returned HTTP 404 on `data.gov.hk`, `pcms2.gld.gov.hk` and `www.gld.gov.hk`.

Terms, <https://data.gov.hk/en/terms-and-conditions> (version 1.2):

> You are allowed to browse, download, distribute, reproduce, hyperlink to, and print the Data for both commercial and non-commercial purposes on a free-of-charge basis on condition that:-

- Conditions include compliance with the terms, identifying the source, acknowledging ownership and giving attribution.
- **Indemnity:** one condition begins `you shall indemnify the Government and the Relevant Organisations against any allegations or claims of infringement`, and extends to related costs and losses.
- Translation and adaptation are not in the list of allowed uses.
- No clause on automated access was found. The FAQ (<https://data.gov.hk/en/faq>) says the platform disseminates open data `for free re-use for both commercial and non-commercial purposes`, subject to the terms, and mentions a guide to `help developers to learn how to use the APIs`.

Fields in the published definition (read from the PDF): tender reference, issue and closing date and time (Hong Kong time), subject, quantity description, application, delivery schedule, requisitioning and issuing departments, enquiry contacts, download-only, revision, new and addendum indicators, status (issued, cancelled or suspended) and a record link. Text fields such as subject and department come in English and Chinese. No field named for specification requirements is listed. Whether tender documents are accessible has not been checked.

#### How a tender is traced

- `feed_link` is the data file address followed by `#record-N`. N is the record's position in the fetched file, counted from 1 and including rejected records.
- `#record-N` is this project's own label. It is not an address from the publisher, and it should not be expected to open that record.
- The online address gives the whole file as published at the time of the visit, not necessarily the copy used in a run. Position N there may be a different tender.
- The proof is `hk-gld/feed.xml` in the run folder. Its SHA-256 is recorded in `hk-gld/fetch.json` and `selection.json`.

#### Feed result

Fetched once on 2026-11-27 at 13:17 UTC (21:17 in Hong Kong). The file's `GenerationDate` is `2026-11-27 13:56:23`. SHA-256: `c5d1cc961ad0c0ad036c525124b57b735f09aa4ea3c912a08374ffa43ec5b6d4`.

| Measure | Result |
|---|---|
| Records | 47 |
| Open: status `I` and closing after the fetch time | 47 |
| Issued on 27 November | 7 |
| Issued on a Friday | 41 of 47 |
| Length of the English quantity description, in characters | Median 35, maximum 110 |
| Matched an equipment keyword | 0 |
| Matched a broad electrical term | 12 |

- Subject, quantity description and application fields were searched in English and Chinese.
- Equipment keywords: `switchgear`, `switch gear`, `switchboard`, `switch board`, `distribution board`, `panelboard`, `panel board`, `power monitoring`, `energy monitoring`, `power meter`, `circuit breaker`, `配電板`, `配電箱`, `配電櫃`, `掣櫃`, `掣板`, `開關櫃`, `開關設備`, `斷路器`, `電力監控`, `能源監察`, `電力監察`.
- Judgement from reading the English titles: none asks primarily for medium- or low-voltage switchgear, distribution boards or power monitoring systems. Equipment inside a larger purchase cannot be ruled out from a title.
- Record links were not followed. Tender documents and specification access have not been checked.
- The Friday pattern describes this snapshot only. It suggests that some daily runs may contain no new tenders.

`archsd.gov.hk` also returned HTTP 404 for `robots.txt` and `tdmrep.json`. Search results list other Hong Kong tender datasets. Their pages and files were not checked.

### Other Hong Kong feeds

The developer guide, <https://data.gov.hk/en/help/ckan-api-development-guide>, says the platform provides APIs `for developers to access metadata programmatically for open data that are published on DATA.GOV.HK`. It supports programmatic access to the catalogue. It does not itself speak about each data file.

- The official `package_list` call returned 3,887 dataset IDs. A filter for tender, procurement and contract terms in the IDs matched 43. Eight likely tender-related ones were looked up with `package_show`.
- A web search limited to `data.gov.hk` was also used. This was **not an exhaustive search**: an ID filter can miss datasets.
- Before each of the four feeds below, `robots.txt` and then `tdmrep.json` returned HTTP 404, and no opt-out header was recognised. They fall under the approved interpretation.
- Titles or subjects were searched with the English equipment keywords listed above. **None matched in any of the four.**

| ID | Data file | Result on 2026-11-27 |
|---|---|---|
| HK-2 | <https://www.archsd.gov.hk/en/psi/tender.json> | 265 entries. The file is not valid JSON (missing commas between entries was observed). 255 removal dates were read, from 2020-12-29 to 2027-01-08. 4 are 2026-11-27 or later, all construction or refurbishment works by subject. A removal date may not be a closing date |
| HK-3 | <https://www.digitalpolicy.gov.hk/open_data/tender/en/index.data.json> | 2 notices. Both titles also appear in HK-1. No closing date |
| HK-4 | <https://api.hkma.gov.hk/public/tender-invitations?lang=en&segment=tender> | 14 entries issued 2026-10-02 to 2026-11-06. No closing date, so open status is unknown |
| HK-5 | <https://opendata.hkstp.org/corporate/info/v1/tendernotice> | 128 entries posted 2020-08-10 to 2026-11-26, 5 in the last 60 days. No closing date, so open status is unknown |

### Access to tender documents

**Not established.** HK-1 record links point to the e-Tender Box, a website separate from the open data feed, so the approved interpretation does not cover it.

- Its entry page, <https://pcms2.gld.gov.hk/iprod/>, returned a small JavaScript shell. The visible text was `PCMS2 Internet`, with no terms or links found.
- No record link or tender document was opened. The application was not run and its internal calls were not examined.
- Search results indicate that tender documents refer to terms of use published on the e-Tender Box. Those terms have not been read.
- A person using a browser needs to check whether documents are available without login and what the terms say about automated access.

## Mongolia

<https://www.tender.gov.mn/robots.txt> and <https://user.tender.gov.mn/robots.txt> returned identical files.

- General rule: `Content-Signal: search=yes,ai-train=no,use=reference`
- The file sets `Disallow: /` for AI-related crawlers including `GPTBot`, `ClaudeBot`, `anthropic-ai`, `Claude-User`, `CCBot` and `Google-Extended`.
- The file states that restrictions in its content signals are express reservations of rights under Article 4 of EU Directive 2019/790.

Nothing else was requested from either host. `opendata.tender.gov.mn`, which search results describe as an API host, did not resolve on one attempt.

## Mainland China

| ID | Request | Response | Result |
|---|---|---|---|
| CN-1 | <https://www.ccgp.gov.cn/robots.txt> | HTTP 403, `403 Forbidden` | Rules unread. Nothing else requested |
| CN-2 | <https://www.cebpubservice.com/robots.txt> | HTTP 405, `waf_agent_protection_triggered` | The response says the request was identified as automated and blocked. Nothing else requested |
| CN-2 | <https://bulletin.cebpubservice.com/robots.txt> | HTTP 405 | Rules unread. Nothing else requested |

The first CN-2 response also contains text addressed to automated agents. It describes applying for a temporary allowlist exemption, including declaring the agent's name and version, to get past the block. This was not followed, and nothing was sent to the endpoint it names. The source stays excluded.

CN-3: `robots.txt` and `tdmrep.json` on `www.ggzy.gov.cn` returned HTTP 404. The site statement, <https://www.ggzy.gov.cn/home/webStated.html>, says information comes from other platforms and that the source platform prevails if it differs (`相关交易信息如与本平台不一致，请以来源平台信息为准。`). No clause on automated access was found. No listing was opened.

## AI opt-out signals

- The saved `robots.txt` responses were searched for `GPTBot`, `ClaudeBot`, `Claude-`, `anthropic`, `CCBot`, `Google-Extended`, `Perplexity`, `Bytespider`, `Applebot-Extended`, `meta-external`, `Content-Signal` and `Content-Usage`. Matches appeared in the two Mongolian files (see MN-1) and in the `www.cebpubservice.com` block response. The latter match was an example agent name in that response's text, not a crawler rule. Blocked or failed requests did not reveal a site's rules.
- A search of the saved response headers found no TDM, `Content-Signal` or `Content-Usage` header. Three `data.e-gov.go.jp` pages had an `X-Robots-Tag: unavailable_after` header with a date in 2030 or 2036. It is an indexing instruction and does not name AI use. Headers were not saved for every request.
- `/.well-known/tdmrep.json` was requested on `data.gov.tw`, `data.go.kr`, `g2b.go.kr`, `pps.go.kr`, `p-portal.go.jp`, `jetro.go.jp`, `twport.com.tw`, `opendata.ilepb.gov.tw`, `lceb.gov.tw`, `ncfta.gov.tw`, `data.e-gov.go.jp` and `api-catalog.e-gov.go.jp`. No reservation file was found. For the two e-Gov hosts, this check was made after their pages and API had already been requested.
- The same request was sent to `apiservice.mol.gov.tw` before its rejected `robots.txt` response was reviewed. Requests to `pms.sme.gov.tw` and `soa.tainan.gov.tw` timed out.
- The `data.go.kr` home, English home and policy pages have a `noindex, nofollow` robots tag. It is an indexing instruction and does not name AI use.
- ALIO was checked separately on 28 November; see KR-5. Its `robots.txt` was also searched for the names listed above, with no match.
- These checks are limited to the responses above. They must be repeated on the actual data endpoints of any source we select.

## Buyer documents

**Decision by the project lead on 2026-11-29:** ALIO's `findBidList.json` and `findBidDtl.json` may be used again, for selected tenders only, to find each tender's buyer notice and document names. Since 2026-11-30 the program uses them only for tenders that end as GO or REVIEW, with a one-second pause between requests (`src/tender_radar/collect/documents.py`). They remain undocumented by ALIO.

MING Labs asked, on 2026-11-30, that missing specifications be marked "not in source" and that the report count tenders with full documents and with titles only (`docs/answers-round-2.txt`).

### Check of three tenders on ALIO, 2026-11-29

Eight requests to `www.alio.go.kr` from 17:12 to 17:14 UTC. `robots.txt` was unchanged since 28 November and `tdmrep.json` returned HTTP 404. Local copies: `runs/alio-detail-check-20261129/` (Git-ignored).

| Tender | Buyer portal | Notice link | Documents listed |
|---|---|---|---|
| LH, `(사회적협동조합)울산다운2 … 지급자재(분전반) 제작 및 납품` | `ebid.lh.or.kr` | Yes | 1 HWP notice |
| Korail, `재공고 외자 EL8500 주회로차단기 1품목 총액` | `ebid.korail.com` | No | 1 HWP notice |
| KEPCO, `[G012606094]신남원S/S FACTs 제어동 분전반 (19면)` | `srm.kepco.net` | Yes | 5 PDFs, including the purchase and standard specifications |

ALIO wrote Korail's end date as `20261202`, while the others use `2026.12.03`.

### ALIO's attachment section, 2026-12-01

ALIO's detail page has an attachment section. This check asked where those files are and whether the radar may open them.

**From the saved detail records** of the Docker live run `20261201T135009762572Z` (no new requests):
- 73 of 74 records list attachments: 331 entries in all (pdf 178, hwp 132, zip 11, hwpx 6, xlsx 3, and 1 placeholder named `첨부없음`, "no attachment").
- Hosts:
  - srm.kepco.net: 265
  - www.g2b.go.kr: 34
  - ebiz.khnp.co.kr: 15
  - ebid.korail.com: 6
  - ebid.lh.or.kr: 3
  - bid.kogas.or.kr: 1
  - ebid.kwater.or.kr: 1
  - **ALIO itself: 5**, in 3 records: 2 KEPCO cancellation notices and one KICET bid instruction.
- ALIO's page links each entry straight to the buyer's portal, except a bare file number, which it links to `www.alio.go.kr/download/download.json?fileNo=…`.
- **The "바로보기" (quick view) button** opens a third-party viewer, `viewstory.net/previewAjax.do`. ALIO's page passes it ALIO's API key and the file's address on the buyer's portal. It is a route to the same buyer files, not a copy held by ALIO.

**Requests on 2026-12-01, 15:08 to 15:13 UTC,** with User-Agent `tender-radar-check/0.1`. Robots.txt and tdmrep.json were fetched first, then one HEAD request (no body) for one file, only where robots.txt allowed it. No login was attempted. Local copies: `runs/alio-attachment-check-20261201/` (Git-ignored).

| Host | robots.txt | Terms | HEAD for one file |
|---|---|---|---|
| www.alio.go.kr | allows all; tdmrep.json 404 | copyright policy only (quoted under KR-5) | 200, PDF, no login |
| srm.kepco.net | timed out after 30 s | not reached | not sent |
| www.g2b.go.kr | rules for Googlebot only | not found; home page redirects to a sign-in server | 403 |
| ebiz.khnp.co.kr | rules for Googlebot only | not found; login page has `noindex, nofollow` | 200, PDF, no login |
| ebid.korail.com | redirects to an error page | not reached | not sent |
| ebid.lh.or.kr | allows all | not found | 405 (HEAD not allowed) |
| bid.kogas.or.kr:9443 | allows the download path | not found; `COPYRIGHT ⓒ2008 KOGAS ALL RIGHT RESERVED.` | 400 |
| ebid.kwater.or.kr | rules for Googlebot only | not found | 302 to an error page |

**Decision by the project lead on 2026-12-01:** no attachment host is cleared, including ALIO. ALIO's free-use line covers only works whose rights ALIO fully holds, and these files were uploaded by the buyers. The quick-view viewer is not used. Each ALIO-hosted file is reported with its ALIO address, built from its number and never opened.

**An earlier download, recorded here for completeness:** on 2026-11-28 at 20:08 UTC, one KONEPS attachment was downloaded in full during a source check (`runs/g2b-download-check-20261128/04-attachment`): HTTP 200, `application/pdf`, 723,025 bytes, SHA-256 `cab38a64eee4d8475258e0532510510d6b17e9586289d52f1a4f352f3833e0fc`. It had not been recorded in these documents. No code, test or report uses it.

### Buyer portals

No buyer document has been requested. Decisions are kept in `config/document_sites.toml`. Local copies: `runs/buyer-site-check-20261129/` (Git-ignored).

| Portal | Checked (UTC) | Result | Status |
|---|---|---|---|
| `ebid.lh.or.kr` | 2026-11-29 17:15 | `robots.txt` allows all; `tdmrep.json` HTTP 404; no opt-out header. The footer's usage guide, privacy and "Email 무단수집거부" (email collection refused) links call page scripts that were not found in the home page, main page, `main.js` or `ebid_common.js` (6 requests) | Not cleared: terms not found |
| `ebid.korail.com` | 2026-11-29 17:17 | `robots.txt` returned HTTP 307 to `/common/error.html`. Nothing more was requested | Excluded: no rules file |
| `srm.kepco.net` | 2026-11-30 13:00 | `robots.txt` connection timed out after 30 seconds, one attempt. Its maintenance notice gave an end of 30 November 08:00 (no time zone seen) | Not reached |

## Test datasets (not delivery sources)

Checked on 2026-11-29 to test the agent outside East Asia. Neither is used by the program.

| Source | Result |
|---|---|
| EU TED, `ted.europa.eu` | `robots.txt` returned HTTP 429 from CloudFront on the first request, with no body. Treated as a block; nothing more was sent. `api.ted.europa.eu` and `docs.ted.europa.eu` had no `robots.txt` or `tdmrep.json`. The reuse terms are only on `ted.europa.eu`, so TED is not cleared. Local copies: `runs/ted-check-20261129/` |
| UK Find a Tender, `www.find-tender.service.gov.uk` | No `robots.txt` or `tdmrep.json`. The developer page says notice data is under the Open Government Licence. The terms allow reuse under that licence, offer feeds for applications, and prohibit crawling that impairs or disrupts the service. Passes for test use; no notice data downloaded. Local copies: `runs/uk-fts-check-20261129/` |

**Find a Tender downloads for the requirement tests.** Both used the OCDS release package API with `limit=100` and cursor paging. Every page states the Open Government Licence v3.0. Each request is logged with its time, status, URL and SHA-256 in `requests.tsv`.
- **1 December:** 15 requests (`runs/dataset-check-20261201/uk-fts/`).
  - With `stages=tender`, the API returned 1,221 releases for May to December 2026, almost all from Scottish buyers.
- **2 December:** 31 requests (`runs/dataset-check-20261202/uk-equip/`).
  - Without a stage filter, one day (30 November) held 443 releases, with buyers across the UK.
  - Paging back from 30 November, 2 seconds apart, got HTTP 429 at the 31st request, with `retry-after: 120`. The rate limit is about 30 requests in two minutes. Nothing more was sent. A later download should leave 5 to 10 seconds between requests.
- **Finding:** of 1,660 tender notices, 108 have an electrical CPV, and only 7 state any rating or standard in their text. UK notices keep technical specifications in tender documents on buyer portals, which usually need a login and were not opened.
