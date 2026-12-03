# Sources: what the agent uses, and why

The two sources the agent reads, what their terms say, how the agent uses them, and why the other sources checked are not used. The full source check, with every request, time and SHA-256, is available on request. This is a project rule applied to each source, not legal advice.

Translations marked "MT" are machine translations. The original-language text is the evidence.

## The rule

A source is used only if:
- its terms allow automated use, and
- it does not block AI crawlers (`robots.txt` rules for AI agents, `tdmrep.json`, AI opt-out headers or meta tags).

An official open-data download offered under an open-use licence counts as allowing automated use. Anything unclear is excluded. The agent checks `robots.txt` and the AI opt-out file on every run, before downloading.

## Sources used

### South Korea: ALIO bid notices

ALIO (`공공기관 경영정보 공개시스템`, MT: public institution management information disclosure system) lists the bid notices of Korean public institutions such as KEPCO and Korail. It does not cover the national KONEPS system.

- **Page:** <https://www.alio.go.kr/occasional/bidList.do>
- **What it gives:** the page's "CSV download" button returns one month of bid notices, about 11,000 rows, with four columns: title, institution, bid end date and date posted. No link, description, specification or closing time.
- **Access signals:** `robots.txt` allows all (`User-agent: *`, `Allow: /`) and names no AI crawler. `tdmrep.json` is absent. The pages carry a `robots` meta tag `all`, with no `noai`.
- **Terms:** ALIO's copyright policy, <https://www.alio.go.kr/notice/copyright.do>:

  > 공공데이터법 제1조, 제3조에 근거하여 알리오에서 제공하는 공공데이터는 누구나 이용가능하고, 영리 목적의 이용을 포함한 자유로운 활용이 보장됩니다.

  MT: Under Articles 1 and 3 of the Public Data Act, anyone may use the public data ALIO provides, and free use, including for commercial purposes, is guaranteed.

  The policy excludes information that carries third parties' rights, and it does not mention automated access or AI.
- **Official listing:** the national open data portal lists this bid list (<https://www.data.go.kr/data/3034231/fileData.do>) as a free download from ALIO, updated automatically, with `이용허락범위 제한 없음` (MT: no restriction on scope of permitted use). We treat the CSV button as the official download on that basis.
- **How the agent uses it:**
  - It downloads the CSV once per run and keeps the exact file with its SHA-256.
  - For tenders that end as GO or REVIEW only, it asks ALIO's search and detail pages for the buyer's notice link and the names of its documents, one second apart. These are requests ALIO's own website makes; ALIO does not document them.
  - It opens no attachment (see "Buyer documents").

### Hong Kong: Government Logistics Department tender feed

- **Listing:** <https://data.gov.hk/en-data/dataset/hk-gld-gldetb-gldetb-tendernotice>
- **Data file:** <https://pcms2.gld.gov.hk/iportal/TenderNotice.xml>
- **What it gives:** the open tenders issued through the department's e-Tender Box, in English and Chinese: reference, subject, quantity, issue and closing date and time, departments, status and a record link. No specification field. Updated several times a day. 45 to 47 records when checked; none has matched the product search terms so far.
- **Access signals:** `robots.txt` and `tdmrep.json` are absent on `data.gov.hk`, `pcms2.gld.gov.hk` and `www.gld.gov.hk`.
- **Terms:** <https://data.gov.hk/en/terms-and-conditions> (version 1.2):

  > You are allowed to browse, download, distribute, reproduce, hyperlink to, and print the Data for both commercial and non-commercial purposes on a free-of-charge basis on condition that:-

  The conditions include naming the source and an indemnity: the user `shall indemnify the Government and the Relevant Organisations against any allegations or claims of infringement`. The project lead accepted these terms.
- **How the agent uses it:** it downloads the feed once per run and keeps the exact file with its SHA-256. The feed holds staff contact details (email, phone, fax); the copy in this submission has those fields emptied.
- **Tender documents** sit in the e-Tender Box, a separate site whose terms limit use to preparing tenders. The agent does not open it.

## Buyer documents

The agent opens a buyer's documents only from a portal marked cleared in `config/document_sites.toml`. **None is cleared yet**, so every specification is "not in source", and the report counts tenders with full documents and with titles only, as MING asked.

- **Where the documents are:** on 1 December, ALIO listed 331 attachment files for 73 of 74 tenders. 325 were on the buyers' own portals: KEPCO 265, KONEPS 34, KHNP 15, Korail 6, LH 3, KOGAS 1, K-water 1. 5 were on ALIO itself, but they are the buyers' documents, and ALIO's free use covers only works whose rights ALIO fully holds.
- **What the report shows:** each file's name and address. Nothing is opened. ALIO's "quick view" button is not used either: it passes the buyer's file to a third-party viewer.
- **Why the portals are not cleared:**

| Portal | Result |
|---|---|
| KEPCO (`srm.kepco.net`) | Not reached: `robots.txt` timed out; under maintenance earlier |
| KONEPS (`g2b.go.kr`) | Sign-in required; no terms found |
| LH (`ebid.lh.or.kr`) | `robots.txt` allows all, but its terms were not found |
| Korail (`ebid.korail.com`) | No rules file: `robots.txt` redirects to an error page |
| KHNP, KOGAS, K-water | Terms not found |

## Other sources checked, and why they are not used

| Market | Source | Why not used |
|---|---|---|
| South Korea | PPS bid notice API (`data.go.kr`) | Terms allow use, but it needs a service key. The sign-up page offers accounts for Korean nationals and Korean-registered businesses, with identity verification; no route for foreigners was found. See "Open option" below |
| South Korea | National bid notice standard data (`data.go.kr`) | Official API with unrestricted use; needs a use application with the same sign-up |
| South Korea | KONEPS website (`g2b.go.kr`) | Not served to our client |
| South Korea | KEPCO e-procurement and data sites | Not reached: maintenance, then timeouts |
| South Korea | ALIO open data host (`opendata.alio.go.kr`) | No rules file found |
| Japan | Public demand portal (`kkj.go.jp`) | `robots.txt` blocks all crawlers |
| Japan | Procurement portal (`p-portal.go.jp`) | Reuse allowed with conditions; automated access unclear |
| Japan | JETRO (`jetro.go.jp`) | Reuse needs permission |
| Japan | e-Gov catalogue and Digital Agency procurement API | Open to anyone, but no current tender feed identified; the API host was not checked |
| Taiwan | Government e-Procurement (`web.pcc.gov.tw`) | Its terms forbid using its content in any retrieval system without the Public Construction Commission's consent, and a daily tool is one. A consent request was drafted for the customer to send |
| Taiwan | Taipower (`taipower.com.tw`) | Requests blocked |
| Taiwan | Open data catalogue (`data.gov.tw`) | No general tender feed; two sampled agency feeds pass, with 10 open notices between them |
| Hong Kong | Other tender feeds (Architectural Services, Digital Policy Office, Monetary Authority, Science Park) | Pass the rule, but few notices, works only, or no closing date |
| Mongolia | State procurement (`tender.gov.mn`) | Blocks AI crawlers |
| Mainland China | China Government Procurement, tendering platform, public resources platform | Requests refused, automated agents blocked, or no terms on automation |

## Test data (not a delivery source)

The requirement test and the UK example use real notices from **UK Find a Tender** (<https://www.find-tender.service.gov.uk/>), downloaded on 1 and 2 December 2026 through its OCDS API. The site has no `robots.txt` or `tdmrep.json`. Notice data is under the Open Government Licence v3.0, and the terms allow reuse and offer feeds for applications. Requests were 2 seconds apart; at the 31st, the API answered HTTP 429 (a limit of about 30 requests in two minutes), and nothing more was sent. Contact points were left out when the test file was built.

Contains public sector information licensed under the Open Government Licence v3.0.

## Open option: Korean specifications

The official PPS bid-notice API on `data.go.kr` is free, lists no usage restrictions and returns links to attachments (checked 2 December). Still open:
- whether a foreign individual can get a key, or whether the client applies;
- whether the API answers from outside Korea;
- whether the KONEPS terms allow automatic download of the attachments.
