# Official document library

Ask uses these passages for a rule question that no ledger record answers. The text is copied from the
official file, with its page. Our team has not checked these passages, and the app says so.
All files were read on 23 December 2026.

| Document | Issued by | Date | Passages |
|---|---|---|---|
| [The Food Safety and Standards Act, 2006 (amended text)](https://www.mohfw-dohfw.gov.in/static/uploads/2026/10/909196b66389b2a2fdcdbde474952184.pdf) | Ministry of Health and Family Welfare | no date on the file | 15 |
| [FSS (Advertising and Claims) Regulations, 2018: compendium](https://www.fssai.gov.in/upload/uploadfiles/files/Compendium_Advertising_Claims_Regulations_14_12_2022.pdf) | Food Safety and Standards Authority of India | 2022-12-14 | 11 |
| [FSS (Labelling and Display) Regulations, 2020: compendium](https://www.fssai.gov.in/docs/food-law/regulations/Comp_Labelling_Display_Version_IX_04_12_2026.pdf) | Food Safety and Standards Authority of India | 2026-12-04 | 13 |
| [FSS (Licensing and Registration of Food Businesses) Regulations, 2011: compendium](https://www.fssai.gov.in/docs/food-law/regulations/Comp_Licensing_Registration_Version_III_04_12_2026.pdf) | Food Safety and Standards Authority of India | 2026-12-04 | 16 |
| [Notification No. 10/2019-Central Tax: who need not register for GST (goods)](https://gstcouncil.gov.in/sites/default/files/2024-05/notfctn-10-central-tax-english-2019.pdf) | Central Board of Indirect Taxes and Customs, Ministry of Finance | 2019-03-07 | 1 |
| [Notification No. 14/2019-Central Tax: composition scheme](https://gstcouncil.gov.in/sites/default/files/2024-05/notfctn-14-central-tax-english-2019.pdf) | Central Board of Indirect Taxes and Customs, Ministry of Finance | 2019-03-07 | 1 |
| [Notification No. 34/2023-Central Tax: small sellers on online platforms](https://gstcouncil.gov.in/sites/default/files/2024-05/gst-ct-34-2023.pdf) | Central Board of Indirect Taxes and Customs, Ministry of Finance | 2023-07-31 | 2 |
| [Notification No. 56/2018-Central Tax: handmade goods sold to other states](https://gstcouncil.gov.in/sites/default/files/2024-05/notfctn-56-central-tax-english-2018.pdf) | Central Board of Indirect Taxes and Customs, Ministry of Finance | 2018-10-23 | 2 |
| [FAQs on the decisions of the 56th GST Council](https://gstcouncil.gov.in/sites/default/files/2025-09/faq.pdf) | GST Council / Press Information Bureau | 2025-09-03 | 8 |
| [Maharashtra Shops and Establishments (Regulation of Employment and Conditions of Service) Act, 2017](https://cdnbbsr.s3waas.gov.in/s36a4cbdaedcbda0fa8ddc7ea32073c475/uploads/2026/02/20260227837526443.pdf) | Government of Maharashtra | no date on the file | 7 |
| [Pradhan Mantri Mudra Yojana: questions and answers](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2021/dec/doc2021122931.pdf) | Press Information Bureau, Government of India | 2021-12-29 | 8 |
| [PM Vishwakarma: Strengthening Traditional Artisans and Craftspeople](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/sep/doc_9881_20260916_11135601.pdf) | Press Information Bureau, Government of India | 2026-09-16 | 4 |

## Left out on purpose

- Labelling: the nutrition exemptions, because the file prints today's text and the changes due on 1 July 2027 side by side.
- Mudra: the loan sizes, because the 2021 questions and answers are older than the 20 lakh limit. The ledger has the current ones.
- Shops Act: working hours, night work, overtime and penalty sections, because section 1(3) applies them only to shops with ten or more workers.
- Tables whose columns run together when copied, such as the state licence fees and the GST rate schedules.

## Could not be read

| Document | Why |
|---|---|
| MSMED Act, 2006 and the late payment questions (dcmsme.gov.in) | The site's security certificate is not set up correctly, so the download is refused |
| Cosmetics Rules, 2020 (cdsco.gov.in) | The site closes the connection |
| Legal Metrology packaging rules | No current full text found on an official site |
| Toy quality order and other pages on www.pib.gov.in | Not reachable from the build machine |
| Food business turnover limits (foscos.fssai.gov.in) | Not downloaded. The ledger has the checked limit |

## Adding a document

Add one JSON file to `apps/api/app/library/docs`, then run `python -m app.library` in `apps/api`.
