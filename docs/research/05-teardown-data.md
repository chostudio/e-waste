# Teardown data: iFixit, FCC, manuals, and the PartsList

Lane 05, 2026-11-08. "(inference)" marks our own reading of live responses fetched that day, or our reasoning. "(unverified)" marks a claim without a fetched quote.

## TL;DR

- **iFixit API 2.0 is the only usable structured source.** A guide comes back as JSON with steps, parts, tools and prerequisites [4]. Each step holds up to 8 lines [5], and each line has a marker type such as `icon_caution` [6]. A free Community key gives 1,000 content calls a month for noncommercial use [10].
- **Get an API key now.** Requests without a key stop working on January 1, 2027 [7]. Before that, scheduled test outages ("brownouts") return `401` on December 1, 8 and 15–16, 2026 [8]. Judging runs until January 29, 2027, according to `docs/research/01-hackathon.md` (inference).
- **The iFixit Terms (updated 2026-11-06) allow per-request use but forbid what our docs plan.** Passing guide content to Claude for each request as it arrives is allowed [14]. Caching is limited to 24 hours [16], and permanent storage or a derivative dataset is forbidden [17]. That rules out iFixit text in the record/replay fixtures planned in `docs/deployment.md`.
- **Attribution must be visible in the app.**
  - Credit iFixit and the authors, link to the source page, keep the parts and tools links, and keep the warnings [18].
  - The content is CC BY-NC-SA 3.0 [21], and anything adapted from it carries the same license [23].
- **HDD coverage is thin.** iFixit has no guide for the WD5000AAKX. The two HDD guides we can use were written by community members, and their `tools`/`parts` arrays are empty or nearly empty (inference). Fasteners and access paths therefore have to come from the step text.
- **FCC internal photos are a dead end for the demo.**
  - Devices approved under SDoC (Supplier's Declaration of Conformity) carry no FCC ID [33].
  - fcc.gov and fccid.io blocked our scripted requests (inference).
  - The only open FCC dataset covers grantee registrations, not exhibits [30].
- **Right-to-repair laws give owners access to manuals, not a license to republish them** [41]. Link to manufacturer manuals; don't ingest them.

## Findings

### 1. iFixit API 2.0: endpoints, authentication, limits, format

- **Endpoints.** The API covers guides and wiki pages, including category (device) pages [1].
  - `GET /search/{search}` returns guides, device pages, and parts and tools [2]. Its `filter` takes `guide`, `teardown`, `topic` or `item`.
  - `GET /categories` returns the full device tree [3].
  - `GET /wikis/CATEGORY/{title}` returns a device page with `guides[]`, `children`, `ancestors` and `tools` (inference).
  - `GET /guides/{guideid}` returns the full guide [4].
  - There is no standalone parts or tools endpoint, and search reports `totalResults` equal to `limit`, so it cannot count guides (inference).
- **Authentication.** For a script acting for your own account, send an API key as a Bearer token [50]. Requests without a key stop working on January 1, 2027 [7].
- **Limits.**
  - Exceeding the rate limit returns `429`; the actual numbers are not published [9].
  - The Community plan caps usage at 1,000 content calls and 10,000 other calls a month [10].
  - Reading a guide or a device page counts as a content call [11]. At about 3 content calls per job, the free plan covers roughly 300 jobs a month (inference).
- **Response format.** JSON. Each step has `lines[]` (fields `bullet`, `level`, `text_raw`, `lineid`) and `media.data[]` with image URLs on `guide-images.cdn.ifixit.com` (inference).

### 2. Terms and license

- **Noncommercial use.**
  - The Terms say a class project and noncommercial research are not commercial use [12].
  - Commercial production needs a paid plan [13]; the pricing page lists Standard at $100 a month (inference).
  - Whether a Devpost entry with prizes counts as commercial use is not stated. Ask `api@ifixit.com`.
- **AI use.** Using the content with third-party AI to answer one user request is allowed [14]. Training on it is prohibited [15].
- **Retention.**
  - Caching is allowed for up to 24 hours [16].
  - Permanent storage, copying the database, or building a derivative dataset is forbidden [17].
- **Display.**
  - Credit iFixit and the authors, link to the source page, keep the parts and tools links, and keep the warnings [18].
  - Keep the parts purchase links next to any guide we show [19].
  - iFixit may retire the API without notice [20].
- **License.**
  - All content is CC BY-NC-SA 3.0 [21].
  - Reuse needs credit, a link to the license, and a note of any changes [22].
  - Adaptations must carry the same license [23].
- **Showing guide images in our app (inference).**
  - Show image URLs from a live API response, with author, link and license underneath.
  - Don't store copies.
  - Don't use the photos as Blender textures. A textured model would be both stored content and an adaptation.

### 3. Coverage

- **Totals.**
  - The homepage counter showed 63,701 free guides. The number is split across HTML elements, so we could not quote it (unverified).
  - `GET /categories` returned 49,051 category nodes (inference).
- **Common dead devices.** Category subtree sizes, counted from `GET /categories` (inference):

| Device | iFixit path | Categories |
|---|---|---|
| Phone | Phone | 2,986 |
| Printer | Computer Hardware > Printer | 335 |
| Speaker | Electronics > Home Stereo and Theater > Speaker | 317 |
| Mouse | Computer Hardware > Mouse | 306 |
| Keyboard | Computer Hardware > Keyboard | 248 |
| Game controller | Game Console > Computer Game Controller | 118 |
| Router | Computer Hardware > Networking Hardware > Router | 93 |
| Hard drive | Computer Hardware > Storage > Hard Drive | 47 |

- **The demo drive (inference).**
  - Searching `WD5000AAKX` finds only the page for a sibling model, the WD2500AAKX, and that page has zero guides.
  - Searching "hard drive" mostly returns guides for replacing the HDD inside other devices.
- **Two usable community guides.**
  - "WD Blue Hard Drive Teardown" (guide 159818, 15 steps, empty `tools` and `parts`). It covers removing the PCB [24], the head contact block [25], and the coil above the magnet [26].
  - "How To Open A Desktop Hard Drive" (guide 168938). It shows the screw hidden under the sticker [27] and calls for a size 8 Torx [28].
- **Structured fields.**
  - Staff-written guides fill in `tools` and `parts`; the DualSense battery guide lists 4 tools and 1 part (inference).
  - `parts` lists replacement parts to buy [19], not parts worth salvaging.
  - `access_path` and fasteners therefore have to be extracted from `lines[]` by an LLM.

### 4. FCC equipment authorization

- **What is filed.** RF devices must be authorized before they are sold [30]. The application includes photographs of the construction, component placement and chassis assembly [31], which become available for inspection once the grant takes effect [32].
- **Confidentiality (unverified).** FCC workshop slides (April 2022, PDF) say short-term confidentiality lasts up to 180 days and that internal photos can be kept confidential long term.
- **No FCC ID for SDoC devices.** A device approved under SDoC carries a non-FCC identifier [33]. The demo HDD most likely has no FCC exhibits (inference).
- **Access (inference).**
  - fcc.gov, including the OET (Office of Engineering and Technology) search, returned Akamai `403 Access Denied` to scripted requests.
  - fccid.io advertises exhibits and photos [34], but its device pages returned a "Security check" page instead.
  - fccid.io's `robots.txt` disallows `ViewExhibitReport`.
  - We did not try to bypass either block.
- **Value (inference).** Internal photos show boards, antennas and batteries, which is useful for the safety gate. They contain no disassembly steps.

### 5. Service manuals and right-to-repair law

- **Apple Self Service Repair** provides parts, tools and repair manuals [35]. We did not check other makers' portals (unverified).
- **New York.** Covers equipment first sold on or after July 1, 2023 [36].
- **Minnesota.** "Documentation" means what the manufacturer gives its authorized repairers [37]. Covers equipment sold on or after July 1, 2021 [38].
- **Oregon (ORS 646A.850).**
  - Manufacturers must give owners what they give authorized repairers [39].
  - Documentation must be free [40].
  - The law requires no license of copyrights [41].
  - Equipment first sold before July 1, 2015 is excluded [42].
- **California.** Manufacturers must supply parts, tools and documentation [43]. The 3- and 7-year support tiers are unverified.
- **EU.** Directive 2024/1799 applies from July 31, 2026 [44]. It requires information about repair services, not service manuals [45].
- **What this means for us (inference).** HDD makers run no authorized internal-repair program, so these laws give nothing for platters. Where the laws do apply, they help an owner read a manual. They don't let us copy it.

### 6. Other structured sources

- **Wikidata.** Property P9617 holds iFixit device IDs [29], but only 262 items use it (inference, SPARQL count).
- **Datasheets.** Nexar's free tier allows 100 matched parts [46].
- **HDD salvage notes.**
  - Opening a drive typically takes Torx T4, T6 and T8 [47].
  - A drive yields two crescent-shaped magnets [48].
  - The spindle motor is brushless DC and needs a driver circuit to run [49].
  - The Make article is from 2015.
- **Other device types.** Salvage lists for printers, speakers and mice came only from forum posts we could not quote (unverified).

### 7. Recommended Teardown agent design

**Source priority:**

1. iFixit guide for the exact model.
2. iFixit guide for the product family or category, found by walking `ancestors` and `children`.
3. Link to the manufacturer's manual.
4. For radio devices, an FCC ID link that the user opens.
5. A category template written by the team.

**Extraction:**

1. **Parse.** Map `tools[]` to `tools_required` and `icon_caution` lines to hazard candidates. Keep `parts[]` only for display.
2. **Extract with Claude.** One tool-use call with a strict schema emits `{verb, object, fastener_count, fastener_type, step_ref, lineid}` per step. For each part, it also lists the parts removed earlier that cover it.
3. **Validate.**
   - Every `lineid` exists in the guide.
   - Every id referenced exists.
   - The dependency graph has no cycles and agrees with the step order.
   - Anything without support gets `basis: "inference"`.
4. **Merge.** Take `salvage_value` and `reusable_as` from the category template.

**Sources.** `sources[]` records the guide id, revision id, authors, license and retrieval time, and `source` points into it (for example `S1#step10`). Store only references and our own wording, and re-fetch guide content for display.

**No guide found.** Use `templates/<category>.json` with `basis: "template"` and confidence ≤ 0.5. Ask the user for one photo of the opened device to confirm the parts.

**Worked example.** Built from [24]–[28], [47] and [48]:

```json
{
 "device": {"brand":"Western Digital","model":"WD5000AAKX","source_match":"family"},
 "sources": [
  {"id":"S1","kind":"ifixit_guide","guideid":159818,"url":"https://www.ifixit.com/Teardown/WD+Blue+Hard+Drive+Teardown/159818","authors":["Wieli"],"license":"CC BY-NC-SA 3.0","community":true},
  {"id":"S2","kind":"ifixit_guide","guideid":168938,"url":"https://www.ifixit.com/Guide/How+To+Open+A+Desktop+Hard+Drive/168938","authors":["gamer_Kat"],"license":"CC BY-NC-SA 3.0","community":true},
  {"id":"S3","kind":"web","url":"https://makezine.com/article/science/energy/salvage-neodymium-magnets-old-hard-drive/"},
  {"id":"T1","kind":"template","ref":"templates/hdd_35.json"}],
 "parts": [
  {"id":"pcb","name":"Controller PCB","qty":1,"salvage_value":"low","reusable_as":["decor"],"access_path":[],"source":"S1#step2"},
  {"id":"lid","name":"Top cover","qty":1,"salvage_value":"medium","reusable_as":["clock backplate"],"access_path":[],"source":"S1#step4"},
  {"id":"head_dock","name":"Head parking ramp","qty":1,"salvage_value":"low","reusable_as":[],"access_path":["lid"],"source":"S1#step6"},
  {"id":"vcm_top_plate","name":"Upper magnet plate (guide: bridge)","qty":1,"salvage_value":"high","reusable_as":["fridge magnet"],"access_path":["lid"],"source":"S1#step7","basis":"inference"},
  {"id":"head_flex_block","name":"Head contact block","qty":1,"salvage_value":"low","reusable_as":[],"access_path":["lid","vcm_top_plate"],"source":"S1#step9"},
  {"id":"platter_clamp","name":"Platter clamp (guide: collar)","qty":1,"salvage_value":"medium","reusable_as":["bezel"],"access_path":["lid","head_dock"],"source":"S1#step10"},
  {"id":"platter_1","name":"Platter","qty":1,"salvage_value":"high","reusable_as":["clock face","mirror"],"access_path":["lid","head_dock","platter_clamp"],"source":"S1#step11","basis":"qty unverified"},
  {"id":"head_arm","name":"Actuator arm and heads","qty":1,"salvage_value":"medium","reusable_as":["display piece"],"access_path":["lid","vcm_top_plate","head_flex_block","platter_clamp","platter_1"],"source":"S1#step12"},
  {"id":"vcm_magnet_bottom","name":"Lower voice-coil magnet","qty":1,"salvage_value":"high","reusable_as":["fridge magnet"],"access_path":["lid","vcm_top_plate","head_flex_block","platter_clamp","platter_1","head_arm"],"source":"S1#step14"},
  {"id":"spindle_motor","name":"Spindle motor (BLDC)","qty":1,"salvage_value":"medium","reusable_as":["turntable, needs driver"],"access_path":["platter_1"],"source":"T1","basis":"template"}],
 "fasteners": [
  {"type":"Torx T8","count":7,"for":"lid","notes":"6 perimeter + 1 under label","source":"S1#step4,S2#step1-2"},
  {"type":"Torx, size unverified","count":4,"for":"pcb","source":"S1#step2"},
  {"type":"Torx, size unverified","count":2,"for":"vcm_top_plate","source":"S1#step7"},
  {"type":"Torx, size unverified","count":2,"for":"head_flex_block","source":"S1#step9"},
  {"type":"Torx, size unverified","count":3,"for":"platter_clamp","source":"S1#step10"}],
 "tools_required": ["Torx T8","Torx T6","Torx T4","spudger"],
 "hazards": [{"part":"vcm_magnet_bottom","kind":"pinch","severity":"medium","source":"T1"}]
}
```

## Implications for e-waste

**Keep**

- iFixit as the primary source (`README.md` "How it works", step 4).
- The hidden-screw step in `docs/demo-project.md` "Manual"; the guides support it [27].

**Change**

- `docs/architecture.md`, "3 · Teardown":
  - The Tools line should name iFixit search, `/wikis/CATEGORY` and `/guides/{id}`. The API has no parts or tools endpoint, which contradicts the doc.
  - Add `sources[]`, `basis` and step anchors to `PartsList`, and add category templates.
- `docs/architecture.md`, "Design principles". Stored artifacts should hold only iFixit references and our own wording; keep raw iFixit responses in Redis for at most 24 hours [16][17].
- `docs/deployment.md`, "Record and replay". Fixtures must not contain iFixit text. Build the demo HDD fixture from our own teardown photos and wording.
- `docs/deployment.md`, "AWS account conventions". Add `/app/e-waste/ifixit-api-key` [7].
- `docs/architecture.md`, "Viewer behaviour". Add an attribution card, and keep the warnings and part links [18][19].
- `docs/demo-project.md`, "Manual".
  - Add a step to remove the PCB [24].
  - Take the platter out before the head arm, as the cited guide does.
  - The claim "iFixit has HDD teardown guides" holds only at the product-family level, and the guides are community-written.

**Drop**

- Automated FCC lookup: the FCC node in the `README.md` diagram and the FCC tool in `docs/architecture.md` "3 · Teardown". Replace it with an FCC ID link that the user opens, for radio devices only.

## Risks and open questions

- **Licensing questions for iFixit.** Does a prize-bearing hackathon entry count as commercial use? Is a derived `PartsList` a "derivative dataset" [17]? Email `api@ifixit.com` before December 4.
- **Call quota.** The 1,000-call hard limit [10] will run out during development unless replay is the default mode.
- **Unstable Terms.** The Terms changed two days ago and may change again without notice [20].
- **Unverified details.**
  - Community guides are not reviewed by iFixit staff.
  - Internal Torx sizes and the WD5000AAKX platter count are unverified.
  - The FCC confidentiality rules, the California support tiers and EU Ecodesign manual requirements are also unverified.
- **Bedrock training on our inputs** [14][15] is covered by lane 09.

## Sources

1. iFixit API 2.0 OpenAPI spec (info). https://www.ifixit.com/api/nextjs/openapi (fetched 2026-11-08)
2. Same spec, search. https://www.ifixit.com/api/nextjs/openapi
3. Same spec, categories. https://www.ifixit.com/api/nextjs/openapi
4. Same spec, guide schema. https://www.ifixit.com/api/nextjs/openapi
5. Same spec, step lines. https://www.ifixit.com/api/nextjs/openapi
6. Same spec, line bullet. https://www.ifixit.com/api/nextjs/openapi
7. Same spec, anonymous access. https://www.ifixit.com/api/nextjs/openapi
8. Same spec, brownouts. https://www.ifixit.com/api/nextjs/openapi
9. Same spec, rate limiting. https://www.ifixit.com/api/nextjs/openapi
10. iFixit API Pricing. https://www.ifixit.com/Developers/Pricing
11. iFixit API Pricing, FAQ. https://www.ifixit.com/Developers/Pricing
12. iFixit Terms of Use, API (updated 2026-11-06). https://www.ifixit.com/Info/Terms_of_Use
13. Terms, Free Use. https://www.ifixit.com/Info/Terms_of_Use
14. Terms, API Rules. https://www.ifixit.com/Info/Terms_of_Use
15. iFixit OpenAPI spec (info). https://www.ifixit.com/api/nextjs/openapi
16. Terms, API Rules. https://www.ifixit.com/Info/Terms_of_Use
17. Terms, API Rules. https://www.ifixit.com/Info/Terms_of_Use
18. Terms, API Rules. https://www.ifixit.com/Info/Terms_of_Use
19. iFixit API Pricing, FAQ. https://www.ifixit.com/Developers/Pricing
20. Terms, Suspension. https://www.ifixit.com/Info/Terms_of_Use
21. iFixit Content Licensing. https://www.ifixit.com/Info/Licensing
22. Content Licensing, Attribution. https://www.ifixit.com/Info/Licensing
23. Content Licensing, Share Alike. https://www.ifixit.com/Info/Licensing
24. WD Blue Hard Drive Teardown (2023-04-08). https://www.ifixit.com/Teardown/WD+Blue+Hard+Drive+Teardown/159818
25. Same guide. https://www.ifixit.com/Teardown/WD+Blue+Hard+Drive+Teardown/159818
26. Same guide. https://www.ifixit.com/Teardown/WD+Blue+Hard+Drive+Teardown/159818
27. How To Open A Desktop Hard Drive. https://www.ifixit.com/Guide/How+To+Open+A+Desktop+Hard+Drive/168938
28. Same guide. https://www.ifixit.com/Guide/How+To+Open+A+Desktop+Hard+Drive/168938
29. Wikidata Property P9617. https://www.wikidata.org/wiki/Property:P9617
30. EAS Grantee Registrations dataset (updated 2021-03-22). https://catalog.data.gov/dataset/eas-equipment-authorization-grantee-registrations
31. 47 CFR 2.1033. https://www.law.cornell.edu/cfr/text/47/2.1033
32. 47 CFR 0.457. https://www.law.cornell.edu/cfr/text/47/0.457
33. 47 CFR 2.1074. https://www.law.cornell.edu/cfr/text/47/2.1074
34. FCCID.io. https://fccid.io/
35. Apple Self Service Repair. https://support.apple.com/self-service-repair
36. NY GBL 399-NN. https://www.nysenate.gov/legislation/laws/GBS/399-NN
37. Minn. Stat. 325E.72. https://www.revisor.mn.gov/statutes/cite/325E.72
38. Same statute. https://www.revisor.mn.gov/statutes/cite/325E.72
39. ORS 646A.850. https://www.oregonlegislature.gov/bills_laws/ors/ors646A.html
40. Same chapter. https://www.oregonlegislature.gov/bills_laws/ors/ors646A.html
41. Same chapter. https://www.oregonlegislature.gov/bills_laws/ors/ors646A.html
42. Same chapter, 646A.856. https://www.oregonlegislature.gov/bills_laws/ors/ors646A.html
43. StopWaste, California right to repair (updated 2026-06-05). https://www.stopwaste.org/resource/californias-new-right-repair-law-january-2024
44. European Commission, repair of goods. https://commission.europa.eu/law/law-topic/consumer-protection-law/directive-repair-goods_en
45. Same page. https://commission.europa.eu/law/law-topic/consumer-protection-law/directive-repair-goods_en
46. Nexar API. https://nexar.com/api
47. Make:, Salvage Neodymium Magnets (2015-12-10). https://makezine.com/article/science/energy/salvage-neodymium-magnets-old-hard-drive/
48. Same article. https://makezine.com/article/science/energy/salvage-neodymium-magnets-old-hard-drive/
49. The Wiert Corner (2024-07-22). https://wiert.me/2024/07/22/reusing-the-motors-and-magnets-of-your-old-hard-drives/
50. iFixit OpenAPI spec, authentication. https://www.ifixit.com/api/nextjs/openapi
