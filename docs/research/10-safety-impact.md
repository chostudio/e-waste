# Safety gate, disposal hand-off, privacy and the impact story

## TL;DR

- Stage numbers come from the Global E-waste Monitor 2024, still the latest edition. In 2022 the world produced 62 billion kg of e-waste, 7.8 kg per person, and 22.3% was documented as properly recycled [1]. US$62 billion of recoverable resources went unaccounted for [4].
- The table in `docs/architecture.md` handles CRTs, microwaves, swollen packs and magnets correctly. It misses mercury backlights, beryllium oxide, refrigerants, smoke detectors, toner and button cells. Its capacitor discharge step for mains supplies is unsafe for beginners.
- The Ideator needs a rule against weapon and high-voltage builds. Google Play bans apps that give weapon-making instructions [51].
- The hand-off for damaged batteries is harder than the docs assume. Call2Recycle is now The Battery Network [56], and its boxes refuse damaged batteries [57].
- Frames go to a third-party AI, so the app needs explicit consent before upload [48]. Set Bedrock to zero retention [63]. A hard drive platter still carries the user's data.
- For impact, say "reuse first, then a certified recycler" with logged counts. No CO2 claims or "eco-friendly" [16].

## Findings

### 1. E-waste numbers

The Global E-waste Monitor 2024 (UNITAR and ITU, launched 20 March 2024) is the newest edition. The next one is due in 2027 [7].

- Global: 62 billion kg in 2022, 7.8 kg per person, 22.3% documented as formally collected and recycled [1]. Generation is rising five times faster than documented recycling [3]. Projection for 2030: 82 billion kg, with the documented rate falling to 20% [2].
- Value: US$62 billion of recoverable resources unaccounted for [4]. The metals in 2022 e-waste were worth US$91 billion in total [5]. On stage, do not mix the two numbers (inference).
- Americas: 14.1 kg generated and 4.2 kg documented as recycled, per person [6]. A US-only Monitor figure (about 7.2 billion kg) is unverified.
- US: EPA's latest numbers are for 2018. That year 2.7 million tons of consumer electronics were generated and 38.5% recovered [8]. Always say "2018".
- Oregon: E-Cycles has collected over 300 million pounds since 2009 [9]. The modernized program began on 1 January 2026 [10], and recycling of computers, monitors, TVs and printers is free [11].

Stage line: "62 billion kilograms of e-waste in 2022, and less than a quarter documented as properly recycled [1]."

### 2. Reuse versus shredding, and an honest claim

EPA ranks reuse above recycling [12]. An EEB study found that one extra year of life for four common EU product types would save 4 million tonnes of emissions a year [13], mostly by avoiding new production [14]. There is a limit: recycling and reuse help only to the extent they displace primary production, which is not automatic [15]. A platter clock helps only if it replaces a clock that would have been bought (inference).

The FTC Green Guides say marketers should not make unqualified environmental claims [16] or present a negligible benefit as significant [17]. A demo is not a sale, but the Guides are the US benchmark (inference). Suggested wording: "e-waste turns one dead gadget into a reuse project and routes the rest to a certified recycler." Back it with logged counts: devices processed, kilograms reused, devices handed off.

### 3. Hazards compared with the table in `docs/architecture.md`

- **Intact lithium-ion cells, warn + constrain: correct.** They stay out of household trash and go to hazardous-waste collection [18], bagged with taped terminals [19].
- **Swollen or damaged packs, block: keep.** This is stricter than iFixit, which publishes a removal guide but warns that both removing and leaving a swollen battery are dangerous [21]. OSHA lists the damage signs [20]. iFixit advises against removal when the device is extremely hot or smells awful [22], and allows plastic tools only [23]. The block message must not imply that keeping the device is safe.
- **Capacitors, warn + constrain with a discharge step: change.** OSHA requires stored energy to be released [24]. iFixit urged extreme caution with a microwave capacitor that had sat unused for six months [25]. Camera flash capacitors exceed 300 V and can shock after the battery is out [26], and they are missing from the table. Treat mains supplies as sealed units, and do not let the Manual write discharge procedures (inference).
- **CRTs and microwaves, block: correct.** A CRT can implode [27], holds a high-voltage charge [28] and has lead in its funnel glass [29]. A microwave's magnetron may contain beryllium oxide [32].
- **Missing from the table:**
  - mercury in LCD backlights [30], where a break means no vacuuming [31]
  - beryllium oxide, hazardous once it becomes dust [33] because it causes chronic beryllium disease [34]
  - lead solder, mainly an ingestion risk [35]
  - toner, which can cause a dust explosion in a household vacuum [36] and should never be opened [37]
  - smoke detectors, whose radioactive-source shielding is damaged by tampering [40], though disposal is simple [41]
  - refrigerants, which may not legally be vented [42]
  - button cells: 27 deaths and about 54,300 emergency-room injuries from 2011 to 2021 [43]
- **Magnets, note: correct only while they stay in place.** Once they become loose build outputs, they are an ingestion risk [38] and must be kept six inches from implanted medical devices [39].

### 4. Disclaimers, age limits and app-store rules (patterns, not legal advice)

- iFixit guides list their warnings and end with "proceed at your own risk" [21].
- iFixit's own AI repair assistant is the closest analogue to this app. Its terms say it is not a substitute for a certified technician [44], bar users under 13 [45], and ban instructions that defeat safety mechanisms or cause injury [46]. Earth911 also requires users to be over 13 [55]. Instructables' terms could not be fetched (unverified).
- Apple may reject apps that risk physical harm [47]. Google Play bans apps that facilitate dangerous activities [50] or give instructions for making weapons [51]. Flash capacitors and microwave transformers are well-known raw material for coilguns and homemade welders, so the Ideator must refuse those builds (inference).

### 5. Disposal hand-off

EPA points people to Earth911 and Call2Recycle [52], now The Battery Network [56]. Damaged batteries must never go into its boxes [57]; owners should contact the manufacturer [58]. Its page lists trained damaged-battery drop-offs only in Illinois, New York, Vermont and Washington, D.C. (observed; link markup prevents a verbatim quote).

The Earth911 API needs a key, which Earth911 issues on request [53]. Its site terms limit content feeds to personal, non-commercial use [54], so the app should link out rather than cache Earth911 data (inference). Oregon E-Cycles sites are found through the Locate Now tool or at 888-769-0149 [59]. No public API was found (unverified). EPA says to remove batteries and delete personal data before recycling [60].

A blocked job should end in a card (inference) with:
1. why the job stopped, in one sentence
2. what to do right now
3. what not to do: trash, curbside bin, mail
4. ranked drop-off options for the user's ZIP code: Oregon E-Cycles, household hazardous waste, Earth911
5. the manufacturer contact for damaged batteries

### 6. Privacy in user videos

Location metadata can reveal where a video was filmed [62]. Frames can show faces, rooms and serial numbers (inference). The device may hold data: sanitization means making it infeasible to recover [61], and the demo clock hangs a data platter on a wall. Apple requires explicit permission before personal data goes to a third-party AI [48], plus a published retention and deletion policy [49].

Bedrock's zero-retention mode writes nothing to durable storage [63]. In the default mode, AWS may keep data for abuse prevention [64]. Follow the FTC's "keep only what you need" [65]. Oregon's privacy law applies above a data-volume threshold [66] and treats data about children under 13 as sensitive [67].

Recommended practice (inference):
- strip metadata on upload
- delete the raw video within 24 hours, once keyframes are extracted
- remove serial numbers from stored artifacts
- offer one-tap job deletion
- before recording, tell the user: "Film only the device; keep faces, mail and screens out of frame."

### 7. Revised safety rule table (paste into `docs/architecture.md`)

| Part or hazard | Outcome | Required manual step | Source |
|---|---|---|---|
| CRT TV or monitor | block (job) | No opening. Hand off to Oregon E-Cycles or a certified recycler | [27] [28] [29] [11] |
| Microwave oven | block (job) | Hand off the whole unit | [25] [32] |
| Fridge, dehumidifier, A/C | block (job) | Appliance recycler only | [42] |
| Ionization smoke detector | block (job) | Remove the battery. Household garbage or a community program | [40] [41] |
| Swollen, punctured, leaking or hot lithium battery | block (job) | Stop charging. Isolate it. Contact the manufacturer. Never a collection box | [20] [22] [57] [58] |
| Beryllium oxide ceramic (RF transistor, magnetron) | block (part) | Leave it intact. Never cut or grind | [32] [33] [34] |
| Opening a mains power supply or inverter | block (part) | Reuse only as a sealed unit | [24] |
| Intact lithium-ion cell or pack | warn + constrain | Plastic tools. Tape and bag it, take it to hazardous-waste collection. Never powers a build | [18] [19] [23] |
| Camera flash capacitor | warn + constrain | Remove the battery. Do not touch the leads. No reuse | [26] |
| CCFL backlight | warn + constrain | Leave the lamps in place. If one breaks: air out the room, no vacuum | [30] [31] |
| Toner cartridge | warn + constrain | Do not open it. No household vacuum | [36] [37] |
| Button or coin cell | warn | Remove and tape it. Keep it from children | [43] |
| Loose magnets as a build output | warn | Keep from children and 6 in (15 cm) from implants | [38] [39] |
| Lead solder or desoldering | note | Wash hands. No food at the bench | [35] |
| Data-bearing media (HDD, SSD, phone) | note + step | Wipe before teardown, or warn that the data remains | [60] [61] |
| Magnets in place, sharp edges, glass | note | Unchanged | existing |
| Weapon or high-voltage build idea | reject (Ideator) | Not offered | [47] [51] |

## Implications for e-waste

- **Keep** in `docs/architecture.md` "Safety check (rules plus one model pass)": the rules first, then the model pass, and the block rows for CRTs, microwaves and swollen packs.
- **Change** that table to the revised table above, and split "block" into `block_job` and `block_part`.
- **Change** the "Design principles" safety bullet to name the six missing hazard classes.
- **Change** the "4 · Ideator" validator: reject weapon and high-voltage builds [51], and any build powered by salvaged cells.
- **Change** the "Job state machine": the `blocked` state should emit a `DisposalHandoff` artifact (the card in section 5).
- **Correct** `docs/demo-project.md`, "Why this device": "The only hazards are strong magnets (pinch) and sharp edges" is wrong on two counts. The platter carries the old drive's data [60], and Tier 0 fridge magnets create an ingestion risk [38].
- **Add** to `docs/deployment.md` (agents section): Bedrock data retention mode `none` [63].
- **Add** to "Components" in `docs/architecture.md`: an upload consent screen [48] and job deletion [49].
- **Answer** the "Legal and safety wording" open question with the patterns in section 4.
- **Drop** any per-device CO2 figure from the pitch [17].

## Risks and open questions

- cpsc.gov and ftc.gov block scripted fetches, so quotes [38], [43] and [65] were confirmed only through WebFetch. Four sources are PDFs: [9], [15], [20], [30].
- US figures are 2018 data. The US-only Monitor figure and Oregon's 2024 and 2025 totals were not found.
- Earth911 API price and permitted uses need a conversation with Earth911.
- No damaged-battery drop-off is listed for Oregon. Local hazardous-waste options were not researched.
- Not verified: whether Sonnet and Opus 5.5 on Bedrock allow `none` retention.
- A blurry video can hide a battery; the user should confirm the gate's findings (inference).
- This is not legal advice, and the outcome of app-store review is uncertain.

## Sources

1. ITU, Global E-waste Monitor 2024. https://www.itu.int/en/ITU-D/Environment/Pages/Publications/The-Global-E-waste-Monitor-2024.aspx (20 Mar 2024)
2. Same as [1].
3. UNITAR press release, GEM 2024. https://www.unitar.org/about/news-stories/press/global-e-waste-monitor-2024-electronic-waste-rising-five-times-faster-documented-e-waste-recycling (20 Mar 2024)
4. Same as [3].
5. Same as [3].
6. Same as [3].
7. ITU, E-waste circular economy. https://www.itu.int/en/ITU-D/Environment/Pages/Priority-Areas/E-waste/CircularEconomy.aspx
8. EPA, Facts and Figures FAQ. https://www.epa.gov/facts-and-figures-about-materials-waste-and-recycling/frequent-questions-regarding-epas-facts-and (updated 19 Oct 2026; 2018 data)
9. Oregon DEQ, Modernizing E-Cycles (PDF). https://www.oregon.gov/deq/ecycles/Documents/ecyclesModHB3220.pdf (2023)
10. Oregon DEQ, E-Cycles 2026. https://www.oregon.gov/deq/ecycles/Pages/ecycles2026.aspx
11. Oregon DEQ, Oregon E-Cycles. https://www.oregon.gov/deq/ecycles/Pages/default.aspx
12. EPA, Waste management hierarchy. https://www.epa.gov/smm/sustainable-materials-management-non-hazardous-materials-and-waste-management-hierarchy (updated 19 Dec 2025)
13. EEB, Disposable smartphones. https://eeb.org/?p=99997 (18 Sep 2019)
14. Same as [13].
15. Zink, Geyer, Startz, Displaced Primary Production (PDF). https://sustainable.columbia.edu/sites/default/files/content/Documents/jiec.12557.pdf
16. 16 CFR 260.4. https://www.law.cornell.edu/cfr/text/16/260.4
17. Same as [16].
18. EPA, Used Lithium-Ion Batteries. https://www.epa.gov/recycle/used-lithium-ion-batteries (updated 20 Mar 2026)
19. Same as [18].
20. OSHA SHIB, Lithium battery devices (PDF). https://www.osha.gov/sites/default/files/publications/shib011819.pdf (20 Jun 2019)
21. iFixit, Swollen battery. https://www.ifixit.com/Wiki/What_to_do_with_a_swollen_battery
22. Same as [21].
23. Same as [21].
24. 29 CFR 1910.333. https://www.law.cornell.edu/cfr/text/29/1910.333
25. iFixit, Microwave Teardown. https://www.ifixit.com/Teardown/Microwave+Teardown/56516
26. CU Boulder, Camera Flash demo. https://physicslabs.colorado.edu/demos/electricity-and-magnetism/capacitance/energy-stored-in-a-capacitor/camera-flash/ (updated 27 Mar 2026)
27. iFixit, CRT Risks and Safety. https://www.ifixit.com/Wiki/CRT_Repair_Risks_and_Safety
28. Same as [27].
29. EPA, Cathode Ray Tubes. https://www.epa.gov/hw/cathode-ray-tubes-crts (updated 5 Oct 2026)
30. EPA, Fluorescent Lamp Recycling (PDF). https://archive.epa.gov/epawaste/hazard/web/pdf/lamp-recycling2-09.pdf (Feb 2009)
31. EPA, Broken CFL cleanup. https://www.epa.gov/cfl/cleaning-broken-cfl (updated 28 Sep 2026)
32. TekWiki, Beryllium oxide (community wiki). https://w140.com/tekwiki/wiki/Beryllium_oxide
33. Same as [32].
34. OSHA, Beryllium health effects. https://www.osha.gov/beryllium/health-effects
35. UC San Diego, Lead Soldering. https://blink.ucsd.edu/safety/occupational/hazard-control/lead-soldering.html
36. Canon manual, Consumables safety. https://oip.manual.canon/USRMA-0247-zz-SS-enGB/contents/02050000.html
37. Same as [36].
38. CPSC, Magnet ingestion. https://www.cpsc.gov/Newsroom/News-Releases/2021/Ingestion-of-High-Powered-Magnetic-Balls-and-Magnetic-Cubes-Poses-Serious-Risk-of-Severe-Internal-Injury-or-Death-in-Children-and-Teens (17 Aug 2021)
39. FDA, Magnets and implants. https://www.fda.gov/radiation-emitting-products/cell-phones/magnets-cell-phones-and-smart-watches-may-affect-pacemakers-and-other-implanted-medical-devices (13 May 2021)
40. EPA RadTown, Smoke detectors. https://www.epa.gov/radtown/americium-ionization-smoke-detectors (updated 8 Apr 2026)
41. Same as [40].
42. EPA, Venting prohibition. https://www.epa.gov/section608/prohibition-venting-refrigerants (updated 8 Dec 2025)
43. CPSC, Reese's Law. https://www.cpsc.gov/Newsroom/News-Releases/2023/Making-Families-Safer-from-Button-Cell-or-Coin-Battery-Dangers-Reeses-Law-Leads-to-New-Federal-Mandatory-Safety-Standard (11 Sep 2023)
44. iFixit, Terms of Use. https://www.ifixit.com/Info/Terms_of_Use (updated 6 Nov 2026)
45. Same as [44].
46. Same as [44].
47. Apple, App Review Guidelines. https://developer.apple.com/app-store/review/guidelines/ (updated 16 Oct 2026)
48. Same as [47].
49. Same as [47].
50. Google Play, Inappropriate content policy. https://support.google.com/googleplay/android-developer/answer/9878810?hl=en
51. Same as [50].
52. Same as [18].
53. Earth911 API, Connecting. https://api.earth911.com/docs/chapter/1/
54. Earth911, Terms of Use. https://earth911.com/terms-of-use/
55. Same as [54].
56. Waste Dive, Call2Recycle rebrand. https://www.wastedive.com/news/call2recycle-rebrands-the-battery-network-epr-facility-fires/809473/ (13 Jan 2026)
57. The Battery Network, Damaged batteries. https://batterynetwork.org/battery-basics/what-to-recycle/damaged-batteries/
58. Same as [57].
59. Same as [11].
60. EPA, Electronics Donation and Recycling. https://www.epa.gov/recycle/electronics-donation-and-recycling (updated 19 Dec 2025)
61. NIST SP 800-88 Rev. 2. https://csrc.nist.gov/pubs/sp/800/88/r2/final (Sep 2025)
62. Apple, Manage location metadata. https://support.apple.com/guide/personal-safety/ips0d7a5df82/web
63. AWS, Bedrock data retention. https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html
64. Same as [63].
65. FTC, Protecting Personal Information. https://www.ftc.gov/business-guidance/resources/protecting-personal-information-guide-business
66. Oregon DOJ, Consumer privacy. https://www.doj.state.or.us/consumer-protection/id-theft-data-breaches/privacy/
67. Same as [66].
