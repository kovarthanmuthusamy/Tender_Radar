# Draft: request to PCC for consent to read tender notices automatically

**To:** secr@mail.pcc.gov.tw (the contact named in the 政府電子採購網 安全保護聲明, read on 2026-11-30)
**Subject:** 申請同意以自動化方式查閱政府電子採購網招標公告（內部投標評估用途）

Fill in every `[ ]` before sending. Have a native speaker check the Chinese. Send it from the company that will use the tool. An individual developer should not send it.

---

## 中文（正式版本）

行政院公共工程委員會 您好：

我們是 [公司名稱]，[國家／地區] 的 [電機設備供應商／為電機設備供應商開發工具的單位]。我們正在開發一套內部工具，用於找出與中低壓開關設備（52 kV 以下）、配電盤及電力監控系統有關的政府採購招標公告，協助業務人員判斷是否投標。

貴會「安全保護聲明」載明，非經同意，使用者不得以任何形式利用政府電子採購網之內容，使其存在於檢索系統或相類似之場所。因此，在任何自動化查閱之前，我們特此申請貴會同意，並說明擬使用方式如下：

1. **範圍**：僅查閱已公開之招標公告頁面（標案名稱、機關名稱、截止投標日期、採購性質及公告內容），不登入、不下載電子領標文件。
2. **頻率**：每日一次，每次請求間隔至少 [1] 秒，並使用可識別之 User-Agent：[工具名稱及聯絡網址]。
3. **用途**：僅供本公司內部判斷是否投標。不公開、不轉載、不販售，也不提供給第三人。
4. **出處**：每筆資料均保留原公告連結並註明「資料來源：政府電子採購網」。
5. **招標文件**：我們理解依電子採購作業辦法第八條，電子招標文件非經招標機關同意不得重製或轉載。本工具不會自動下載招標文件；如需閱讀，將由依規定領標之人員為準備投標而查閱。

另請教：

- 貴會是否提供每日招標公告之開放資料或介接服務（API）？目前「資料集下載」之招標資料約延遲兩個月，無法用於尚未截止之標案。
- 若同意，是否有其他條件、請求頻率上限或應遵守之技術規範？

如需更多資訊，請與我們聯絡：[聯絡人職稱]，[電子郵件]。

敬祝 順安

[公司名稱]
[日期]

---

## English (for reference; send the Chinese)

Dear Public Construction Commission,

We are [company name], [an electrical equipment supplier / a team building tools for an electrical equipment supplier] in [country]. We are building an internal tool that finds government tender notices for medium- and low-voltage switchgear (up to 52 kV), distribution boards and power monitoring systems, to help our sales staff decide whether to bid.

Your Security Protection Statement says that, without consent, users may not use the content of the Government e-Procurement System in a retrieval system or similar place. Before any automated reading, we therefore ask for your consent. The use would be:

1. **Scope:** only published tender notice pages (title, agency, bid deadline, procurement type and notice text). No login, and no download of electronic tender documents.
2. **Frequency:** once a day, at least [1] second between requests, with an identifiable User-Agent: [tool name and contact URL].
3. **Purpose:** only our internal bid or no-bid decision. Nothing is published, republished, sold or given to third parties.
4. **Attribution:** every record keeps the link to the original notice and states "Source: Government e-Procurement System".
5. **Tender documents:** we understand that under Article 8 of the Regulations for Electronic Procurement, electronic tender documents may not be reproduced or republished without the procuring agency's consent. The tool will not download them. Staff who obtain them in the required way would read them only to prepare a bid.

We would also like to ask:

- Do you offer daily tender notices as open data or through an API? The tender data in "dataset downloads" is about two months behind, so it cannot show tenders that are still open.
- If you consent, are there conditions, request limits or technical rules we should follow?

For more information, please contact [job title], [email].

Yours sincerely,

[Company name]
[Date]

---

## Sources for the statements above
- Security Protection Statement: https://web.pcc.gov.tw/pis/prac/declarationClient/security (updated 98/02/17, read 2026-11-30). It also contains the Article 8 sentence.
- Copyright Statement: https://web.pcc.gov.tw/pis/prac/declarationClient/right (updated 105/02/19, read 2026-11-30).
- Dataset downloads and their licence: https://web.pcc.gov.tw/tps/tp/OpenData/showList. "每個月 5 號會產出 2 個月前的資料" (each month on the 5th, data from two months earlier is produced). Licence: 政府資料開放授權條款-第1版 (Open Government Data License, version 1).
