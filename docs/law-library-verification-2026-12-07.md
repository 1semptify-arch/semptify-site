# Law library verification — 2026-12-07

Task: `task-2be6decd` — verify all 70 law-library entries against official text before public deploy.

## Method

Each entry's citation was checked against the official source for its jurisdiction:

- Federal statutes: `uscode.house.gov` (U.S. Code, official).
- Federal regulations: `ecfr.gov` renderer API (official; the public pages bot-wall automated fetches, the API does not).
- Minnesota statutes: `revisor.mn.gov` (official, including section captions).
- HUD guidance: `hud.gov` / `archives.hud.gov`.
- Cities: `minneapolismn.gov`, `stpaul.gov`, `library.municode.com`, `lims.minneapolismn.gov`, `stpaul.legistar.com`.
- Cases: reporter citations cross-checked (Fritz v. Warthen, 213 N.W.2d 339 (Minn. 1973)).

An entry is marked **vetted** when the citation resolves to real official text and the entry's claims are consistent with it. Where the citation points at a scheme-opening, definitions, or chapter-level section, the page carries a "Check note" saying so. An entry stays **beta** when the citation is wrong, repealed, unverifiable, or there is no official text to check.

Raw fetch data: `data/law_verification_raw.json` (regenerate with `python tools/verify_laws.py --fresh`).
Verified dispositions: `data/law_verification.json`.

## Result

- **48 vetted**, **22 beta** (7 general orientation entries with no citation + 15 with findings below).

## Discrepancies found (entries left beta)

| Entry | Cited | Finding | Correct authority |
|---|---|---|---|
| `continuum_of_care` | 42 U.S.C. § 11302 | § 11302 is the general homeless-person definition, not the CoC program | 42 U.S.C. §§ 11381–11389 |
| `emergency_solutions_grants` | 42 U.S.C. § 11371 | Correct subchapter, but cited section is only the definitions section | §§ 11371–11378 (vetted with note) |
| `housing_quality_standards` | 24 C.F.R. § 982.401 | Section now contains only a cross-reference after 89 FR 38293 (May 2024); detailed HQS moved | 24 CFR 5.703 |
| `emotional_support_animals_hud` | HUD FHEO Notice 2020-01 | Notice was real (issued 2020-01-28) but HUD formally withdrew the guidance in September 2025; entry does not say so | none current — entry needs rewrite or withdrawal note |
| `minneapolis_rent_control_and_just_cause` | Minneapolis Ordinance 2022-15 | Minneapolis has NO rent control or rent stabilization in force. Voters authorized it Nov. 2021 (Charter § 4.1(g)); the 2023 ballot measure failed; just-cause was paused. Pre-eviction notice exists at Minneapolis Code § 244.2060 | entry describes a program that does not exist |
| `st_paul_rent_stabilization` | St. Paul Ordinance 18-101 | Program is real but the citation is wrong: St. Paul Legislative Code ch. 193A (ordinance of Nov. 2, 2021, amended Ord. 22-16, 22-37), a 3% cap | ch. 193A |
| `st_paul_rental_housing_registry` | St. Paul Legislative Code § 246 | Ch. 246 is entertainment districts/alcohol, unrelated. St. Paul has no rental license; operative program is Fire Certificate of Occupancy (ch. 40) + DSI inspections | ch. 40 |
| `minnesota_prompt_payment_contracts` | Minn. Stat. § 326.975 | Section REPEALED in 2007 | prompt-payment provisions not confirmed at a single cite |
| `minnesota_unconscionable_lease_terms` | Minn. Stat. § 504B.121 | § 504B.121 is "tenant may not deny title," not unconscionability; no unconscionability statute found in ch. 504B | common law / UCC 2A-203 by analogy |
| `minnesota_adult_protective_services` | Minn. Stat. § 626.5571 | § 626.5571 establishes multidisciplinary adult protection teams, not APS | § 626.557 (subds. 1a, 11b, 11c) |
| `minnesota_vulnerable_adult_emergency_services` | Minn. Stat. § 626.5571 | Same wrong section; emergency APS referrals sit in § 626.557 subd. 11c | § 626.557 subd. 11c |
| `minnesota_financial_exploitation_vulnerable_adults` | Minn. Stat. § 609.2325 | § 609.2325 is criminal abuse, not financial exploitation | § 609.2335 (protective order § 609.2334) |
| `minnesota_notice_of_sale_new_owner` | Minn. Stat. § 504B.151 | § 504B.151 covers foreclosure/distress notice, not ordinary sales; no general MN sale-notice statute found in ch. 504B | city ordinances cover affordable housing only (Minneapolis sale ordinance; St. Paul Ord. 20-14) |
| `minnesota_tenant_union_protections` | Minn. Stat. § 504B.285 | § 504B.285 is eviction actions/retaliation defense; organizing right is elsewhere | § 504B.212 (tenant right to organize; tenant associations) |
| `minnesota_constructive_eviction` | Minn. Stat. § 504B | Constructive eviction is common law; no statute in ch. 504B | case law |
| `vulnerable_adult_housing_protections` | Minn. Stat. § 504B | Chapter-level cite; accommodation/conservatorship claims point outside ch. 504B | ch. 363A, ch. 524 |

General orientation entries (`entry_access_general`, `eviction_notice_general`, `habitability_general`, `lease_termination_general`, `rent_increase_general`, `retaliation_general`, `security_deposit_general`) have `citation: None` by design and remain beta.

## Verified-with-note entries (vetted, caveats on page)

Scheme-opening or chapter-level citations that resolve correctly but point at a broader authority than the entry describes: `landlord_tenant_as_contract` (ch. 504B), `landlord_commercial_activity` (ch. 322C + ch. 333 — entity statutes only), `minnesota_lease_renewal_nonrenewal` (§ 504B.135 plus §§ .144–.147), `minnesota_condemnation_unfit_housing` (§ 463.15 definitions of the .15–.26 scheme), `emergency_solutions_grants` (§ 11371 definitions of ESG subchapter), `shelter_plus_care` (§ 11381 et seq. = CoC subchapter, as the entry itself notes), `hud_public_housing` (§ 1437 subchapter opening), `hud_income_limits` (§ 1437a + HUD notices/24 CFR 5.6090), `hopwa` (§ 12901 purpose), `home_investment_partnerships` (§ 12722 purposes), `mckinney_vento_homeless` (§ 11301 findings), `federal_anti_trafficking_housing` (§ 7101 purposes), `minnesota_deceptive_trade_practices` (§ 325F.67 advertising), `minnesota_harassment_of_vulnerable_adult` (§ 609.749 general harassment), `minneapolis_violations_bureau` (ch. 244 + ch. 26 mechanism), `ucc_article_2a_leases` (§ 336.2A-101 short title), `usda_section_515_rural_rental` (§ 1485 + USDA RD), `hud_vash` (§ 2011 references HUD-VASH), `retaliation_protections_accountability` (§ 504B.285 includes organizing note), `minnesota_warranty_of_habitability` (§ 504B.161 + Fritz v. Warthen verified).

## Not independently verified

- `effective_date` values were not checked against historical sources; they are carried from the frozen export.
- Semantic accuracy was checked at the citation + claims level (section captions, scope, key-point consistency), not a clause-by-clause review of every key point.
- Entries whose content is wrong in the app-side source (`data/laws.json` is a frozen export of `modules/app-semptify-fastapi`) need correction upstream; this site's verification file only controls the reviewed/beta label and check notes.

## Addendum — upstream corrections re-verified (2026-12-07, later same day)

The app-side source (`modules/app-semptify-fastapi`, PR #364, merge `9b5e7e44`)
was corrected and this site re-exported via `tools/export_phase2.py`, then
`tools/verify_laws.py` re-run against the new citations.

- **14 entries moved beta → vetted** after their citations were corrected
  upstream and re-checked: `continuum_of_care`, `emergency_solutions_grants`,
  `housing_quality_standards`, `emotional_support_animals_hud`,
  `minneapolis_rent_control_and_just_cause`, `st_paul_rent_stabilization`,
  `st_paul_rental_housing_registry`, `minnesota_prompt_payment_contracts`,
  `minnesota_adult_protective_services`,
  `minnesota_vulnerable_adult_emergency_services`,
  `minnesota_financial_exploitation_vulnerable_adults`,
  `minnesota_notice_of_sale_new_owner`, `minnesota_tenant_union_protections`,
  `vulnerable_adult_housing_protections`.
- **2 entries remain beta by design:** `minnesota_unconscionable_lease_terms`
  and `minnesota_constructive_eviction` — both are common-law doctrines with
  no single official statutory text to check; pages say so.
- **7 general orientation entries** remain beta (no citation by design).
- **New totals: 61 vetted / 9 beta** of 70.
- Five entries were rewritten upstream where the underlying claim was false
  (Minneapolis rent stabilization does not exist; St. Paul has no rental
  license; HUD FHEO-2020-01 withdrawn; § 504B.151 is distressed-sales only;
  no MN unconscionability statute). Pages now describe what the law actually
  says, including where no program exists.
