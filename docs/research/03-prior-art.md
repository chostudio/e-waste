# Prior art for e-waste: what exists, what judges have seen, where it can stand out

Research lane 03, snapshot of 2026-11-08. Devpost blocks WebFetch (HTTP 403), so Devpost pages were read with `curl`; every quote in the evidence file was string-checked against the fetched page.

## TL;DR

- **Identification is a commodity.** iFixit's FixBot identifies a device from a photo and answers from iFixit's guides [1] [2]; Google Lens answers questions about a video [3]. The demo should not spend its first 50 seconds there.
- **"Photo of junk, get reuse ideas" is a crowded hackathon pattern.** I found 15 related projects from 2025 to 2026; three e-waste ones won prizes (ScrapTech, Ai-FixIT, eWasteBeGone) [4] [5] [6].
- **The closest rival to the manual half is Physical Studio Code** (Hack the Valley 11, October 2026): LEGO/IKEA-style hardware guides with a 3D model and photo checks per step; it won a sponsor prize [7] [8] [9]. "LEGO-style 3D manual" alone is no longer novel.
- **Kiroween judges have seen a repair assistant:** FixIt AI won a Kiroween 2025 prize [10] [11]. The 2026 gallery is unpublished, so this year's field is unknown [12].
- **Nothing I found chains the whole flow:** video ID, sourced teardown, safety gate, ideas limited to salvaged parts, animated teardown-then-build manual with AR (inference from the gap table). Pitch the chain and the closed-world rule.
- **Research supports the validator design:** tool-guided LLMs with validity checks produce buildable step sequences [13] [14], and a deterministic filter after the LLM raised disassembly-sequence accuracy [15].
- **Rename.** "e-waste" names the problem, not the product, and existing apps use it [16]. Shortlist: Resurrectronics, Partsmith, Frankenkit, Reanimator, Gadget Afterlife.

## Findings

### 1. Products that identify an object and suggest repair, reuse or builds

| Product | What it does | Platform | Pricing | Traction |
|---|---|---|---|---|
| iFixit FixBot | Photo in, device ID and diagnosis out [1]; grounded in iFixit guides [2] | Web, iOS, Android (unverified) | Free tier; Enthusiast $8.99/month or $79.99/year now [17], $4.99 or $50 at launch [18] | 125,000 guides at launch [19]; no user counts |
| Google Lens | Search by video, ask about moving objects [3] | Google app (inference) | Free (inference) | Over 25 billion searches a month, March 2026 [20] |
| Brickit | Recognizes parts in a photo of bricks [21], suggests builds from what you own [22], step-by-step instructions [23] | iOS, Android (unverified) | Free plus in-app purchases (unverified) | About 22,800 App Store ratings, 4.5 stars (unverified, iTunes API) |
| Upcycle: AI DIY & Upcycling | Photo in [24], AI step-by-step instructions out [25] | iPhone (unverified) | $5.99/week to $69.99 lifetime (unverified) | 3 ratings (unverified) |
| FrankEinstein (2021 concept) | Photo of a product in, upcycling suggestions out [26] | Concept | n/a | Award finalist (older source) |

FixBot owns "identify and fix"; its page covers diagnosis and repair, not reuse (inference). Brickit is the closest analogue to e-waste's *parts in, builds out* loop, for LEGO. Judges will likely ask why e-waste beats a chat assistant with a camera (inference).

### 2. Hackathon projects, 2025 to 2026

"Started" is the page's project-start stamp (unverified). "No badge" means no winner label on 2026-11-08.

| Project | Event | Started | What it built | Result |
|---|---|---|---|---|
| [ScrapTech](https://devpost.com/software/scraptech) | JagHacks 2026 | Mar 2026 | Photo of discarded tech, verdict: revive, salvage or recycle [27] | 1st Place [4] |
| [Ai-FixIT](https://devpost.com/software/ai-fixit) | HackUNCP 2026 | Feb 2026 | Assistant to fix, recycle and upcycle devices [28] | Sustainability track, MLH prize [5] |
| [eWasteBeGone](https://devpost.com/software/ewastebegone) | NTHS Hack 2025 | Mar 2025 | Identifies components, suggests repurposing [29] | General 1st Place [6] |
| [FixIt AI](https://devpost.com/software/fixit-ai-kiroween-edition) | Kiroween 2025 | Dec 2025 | Spooky phone and laptop repair assistant [10] | Bonus: Blog Post [11] |
| [The Graveyard of Forgotten Tech](https://devpost.com/software/the-graveyard-of-forgotten-tech) | Kiroween 2025 | Dec 2025 | Site where old gadgets "rise again" [30] | No badge |
| [Physical Studio Code](https://devpost.com/software/physical-studio-code-bghfx9) | Hack the Valley 11 | Oct 2026 | LEGO/IKEA-style hardware guides [7], three.js 3D model [31] | MLH Best Use of Vultr [9] |
| [CADEX](https://devpost.com/software/cadex) | Hack the North 2026 | Sep 2026 | CAD models plus IKEA-style instructions [32] | Finalist [33] |
| [The Afterlife Compiler](https://devpost.com/software/the-afterlife-compiler) | Arbiter Hacks V1 | Oct 2026 | Components, hazards, next-life routes [34] | No badge |
| [teardown-to-manual](https://devpost.com/software/teardown-to-manual) | UGREEN Hackathon 2026 | Nov 2026 | Teardown photos and voice memos into a reassembly manual and screw map [35] | Pending |
| [Anastylos](https://devpost.com/software/anastylos) | Meta AI Hackathon 2026 | Nov 2026 | Disassembly memory with ArUco scale [36] | Not yet submitted |
| [Upcycle AI](https://devpost.com/software/upcycle-ai) | DubHacks '25 | Oct 2025 | Gemini identifies type, parts, materials [37]; React Native, optional AR [38] | No badge |
| [EasyPiece-y](https://devpost.com/software/easypeice-y) | UIUC Product Hackathon | Oct 2026 | IKEA steps as React Three Fiber animations [39] | No badge |
| [Upcycle Wizard](https://devpost.com/software/upcycle-wizard) | Bolt hackathon | Jun 2025 | Quiz on item, tools and skill, then a plan [40] | No badge |
| [MacGyver Classroom](https://lablab.build/submissions/a27hnqyz0rg8ra0425ftgmwq) | IBM Bob Hackathon (lablab) | May 2026 | Photo of discarded electronics to builds [41], with wiring diagrams and safety guidance [42] | No prize shown |
| [Second Life](https://lablab.build/submissions/zo84ltioy3trym3wq7o4jegm) | AMD Developer Hackathon (lablab) | Jul 2026 | Photo of an item, repair or reuse ideas [43] | No prize shown |

Winners in this space won on triage (revive, salvage, recycle), not on build depth (inference). The instruction generators (Physical Studio Code, CADEX, EasyPiece-y) start from a prompt or a known manual, not a dead device. teardown-to-manual frames itself against FixBot [44], a framing worth borrowing.

### 3. Research and open source on generated instructions

- **LegoGPT / BrickGPT** (CMU) is the first approach for physically stable brick models from text [13]; the open repo won ICCV 2025 Best Paper [45].
- **Prompt-to-Parts** (Dec 2025) uses LDraw as an intermediate format and tool-guided LLMs to produce valid step-by-step sequences [14].
- **Text2VR** (2025) turns task text into animated VR demonstrations [46].
- **Manual2Skill** (2025) uses a VLM to extract structure from instruction images [47], building on **IKEA-Manual**, 102 objects with manuals [48] (2022, older).
- **LLM disassembly planning** (Oct 2025): ensemble plus verifier plus deterministic filter lifted full-sequence accuracy from 0.761 to 0.824 [15], but latency rose from 5.57 s to 32.74 s [49].
- **ecoEDA** (2023, older) suggests salvaged-part substitutions inside KiCad [50].
- **blender-mcp** runs as an add-on that opens a socket server inside Blender [51], which supports the headless caution in `docs/architecture.md` (Modeler).
- An MDPI paper on LLM-assisted "implosion" animations from CAD (Nov 2025) looks relevant, but returned 403 (unverified).

None of these animates a teardown of a consumer device into a new build from its parts (inference).

### 4. Gap analysis

Cells are inference from the cited pages; "not stated" means the page does not mention it.

| Feature | FixBot | Lens | Brickit | Upcycle iOS | MacGyver Classroom | Physical Studio | Afterlife Compiler | Upcycle AI | e-waste (planned) |
|---|---|---|---|---|---|---|---|---|---|
| Video identification | Photo | Yes | Photo | Photo | Photo | No | Not stated | Photo | Yes |
| Grounded teardown sources | iFixit | Web links | n/a | No | Not stated | No | No | No | Per-fact URLs |
| Safety gate | Not stated | No | n/a | No | Guidance text | No | Flags, refuses teardown | No | Block / constrain / note |
| Build ideas from salvaged parts, tiered | No | No | From owned bricks | Ideas | From visible parts | Prompt-driven | No | Ideas | Three tiers, validator |
| Step-by-step 3D manual | No | No | Steps | Text steps | No | 3D model per step | No | No | Clip per step |
| AR | Not stated | No | Not stated | No | No | Not stated | No | Optional | AR Quick Look |

### 5. Differentiation and pitch

**Novel, so lead with these:**

1. **Closed-world ideation from a sourced teardown.** Every idea uses only parts from a cited parts list, enforced by the Ideator validator. FixBot is grounded but does not ideate; MacGyver Classroom and the upcycle apps ideate without sources (inference).
2. **Safety as a pipeline state.** The Afterlife Compiler refuses dangerous teardown instructions altogether [52]; e-waste teaches safe teardowns and blocks risky devices.
3. **One continuous 3D story:** the user's own device comes apart and becomes the new object, clip by clip, then in AR. Physical Studio Code animates builds from a prompt [7]; I found nobody animating teardown into rebuild (inference).

**Commodity, so de-emphasize:** photo or video ID, repair chat, recycler maps, generic reuse ideas, AR alone [38], and "LEGO-style" as the headline.

**Worth borrowing:** a "check my step" photo [8]; a tools-and-skill quiz to seed `UserInventory` [40]; a screw map [35]; a printed ArUco marker for scale [36]; prepared animations as the fallback [53]; Brickit's "builds from what you already own" framing [22].

### 6. Naming

"e-waste" reads as recycling, not resurrection, and store apps already use it [16]. Collision checks are API snapshots from 2026-11-08 (unverified): iTunes Search (top 50 titles), Google Play search titles, GitHub repos with the name via `gh api`, Devpost search first page.

| Name | App Store | Google Play | GitHub repos | Devpost | Note |
|---|---|---|---|---|---|
| e-waste (current) | 3 eWaste apps | "E-Waste Uncle" and others | 6,418 | Many | Too generic |
| Resurrectronics | 0 | 0 | 0 | 0 | Fits Resurrection: "dead technology back to life" [54] |
| Partsmith | 0 | 0 | 11 | 0 | Outlives Halloween |
| Frankenkit | 0 | 0 | 0 | 0 | Near FrankEinstein [26]; evokes the other category [55] |
| Reanimator | 1 | 0 | 149 | 2 | Crowded |
| Gadget Afterlife | 0 | 0 | 0 | 0 | Near The Afterlife Compiler [34] |

Rejected: Second Life (already a reuse project [43]), Teardown (games, and teardown-to-manual [35]), Lazarus (3,433 repos, unverified).

## Implications for e-waste

- **Change** `docs/demo-project.md`, "Demo script": cut detection and confirmation (0:00 to 0:50) to about 20 seconds; give the time to the parts-to-ideas constraint and the animation. Judges know photo ID from FixBot and Lens [1] [3].
- **Change** `README.md`, "How it works" step 7: lead with "your own device, taken apart and rebuilt", not "LEGO-manual style", which Physical Studio Code already uses [7].
- **Keep** `docs/architecture.md`, "Design principles" (grounding, Ideator validator): the main differentiator. Show a rejected idea live.
- **Keep** `docs/architecture.md`, "Safety check": show one blocked device in the pitch.
- **Change** `docs/architecture.md`, "5 · Manual": add a deterministic `access_path` order check before the Modeler; one model plus filter, not an ensemble, because ensembles cost latency [49].
- **Change** `docs/architecture.md`, "Stretch: native iOS scanning module": try a printed marker for scale before ARKit [36].
- **Add** to `docs/architecture.md`, "Viewer behaviour" (stretch): a "check my step" photo [8].
- **Keep** `docs/architecture.md`, "6 · Modeler" headless caution [51].
- **Drop** the recycler lookup as a pitched feature (keep it in the `blocked` path); ScrapTech and Ai-FixIT already pitch disposal [27] [28].
- **Change** the name in `README.md` before submission.

No statement in `README.md` or `docs/*.md` is contradicted by these sources; "View in AR" and "LEGO-manual style" are accurate but not distinctive.

## Risks and open questions

- Physical Studio Code-like entries may appear in Kiroween 2026; the gallery is unpublished [12].
- iFixit is both a data source and a competitor; its API terms were not checked here.
- If the evidence checker uses WebFetch, Devpost quotes will fail on HTTP 403 even though they are on the pages.
- Winner badges change; UGREEN and Meta results are pending.
- Name checks are not trademark searches.
- Prepare an answer to "why not ChatGPT with a camera?" (inference): grounding, safety gate, closed-world ideas, 3D output.

## Sources

1. iFixit, Meet FixBot (US page). <https://www.ifixit.com/go/fixbot>. accessed 2026-11-08.
2. iFixit, Meet FixBot (US page). <https://www.ifixit.com/go/fixbot>. accessed 2026-11-08.
3. Google blog, Search and Lens updates. <https://blog.google/products-and-platforms/products/search/google-search-lens-october-2024-updates/>. 2024-10 (older; no newer primary source found).
4. Devpost, ScrapTech. <https://devpost.com/software/scraptech>. started 2026-03-28.
5. Devpost, Ai-FixIT. <https://devpost.com/software/ai-fixit>. started 2026-02-22.
6. Devpost, eWasteBeGone. <https://devpost.com/software/ewastebegone>. started 2025-03-09.
7. Devpost, Physical Studio Code. <https://devpost.com/software/physical-studio-code-bghfx9>. started 2026-10-17.
8. Devpost, Physical Studio Code. <https://devpost.com/software/physical-studio-code-bghfx9>. started 2026-10-17.
9. Devpost, Physical Studio Code. <https://devpost.com/software/physical-studio-code-bghfx9>. started 2026-10-17.
10. Devpost, FixIt AI — Kiroween Edition. <https://devpost.com/software/fixit-ai-kiroween-edition>. started 2025-12-05.
11. Devpost, FixIt AI — Kiroween Edition. <https://devpost.com/software/fixit-ai-kiroween-edition>. started 2025-12-05.
12. Devpost, Kiroween 2026 gallery. <https://kiroween.devpost.com/project-gallery>. accessed 2026-11-08.
13. arXiv 2505.05469, LegoGPT. <https://arxiv.org/html/2505.05469v1>. 2025-05.
14. arXiv 2512.15743, Prompt-to-Parts. <https://arxiv.org/abs/2512.15743v1>. 2025-12-10.
15. arXiv 2510.17576, LLM ensemble disassembly planning. <https://arxiv.org/html/2510.17576>. 2025-10-20.
16. App Store, eWaste mobile. <https://apps.apple.com/us/app/ewaste-mobile/id1300048873>. accessed 2026-11-08.
17. iFixit, Meet FixBot (US page). <https://www.ifixit.com/go/fixbot>. accessed 2026-11-08.
18. Engadget, iFixit FixBot app launch. <https://www.engadget.com/general/ifixits-new-app-uses-ai-to-help-you-repair-your-stuff-130000091.html>. 2025-12-09.
19. Engadget, iFixit FixBot app launch. <https://www.engadget.com/general/ifixits-new-app-uses-ai-to-help-you-repair-your-stuff-130000091.html>. 2025-12-09.
20. Nairametrics, AI Overviews at 2 billion users. <https://nairametrics.com/2026/03/17/google-says-ai-overviews-has-hit-2-billion-users-globally/>. 2026-03-17.
21. App Store, Brickit. <https://apps.apple.com/us/app/brickit-your-brick-collection/id1477221636>. accessed 2026-11-08.
22. App Store, Brickit. <https://apps.apple.com/us/app/brickit-your-brick-collection/id1477221636>. accessed 2026-11-08.
23. App Store, Brickit. <https://apps.apple.com/us/app/brickit-your-brick-collection/id1477221636>. accessed 2026-11-08.
24. App Store, Upcycle: AI DIY & Upcycling. <https://apps.apple.com/us/app/upcycle-ai-diy-upcycling/id6756481035>. accessed 2026-11-08.
25. App Store, Upcycle: AI DIY & Upcycling. <https://apps.apple.com/us/app/upcycle-ai-diy-upcycling/id6756481035>. accessed 2026-11-08.
26. Tech4Good Awards, FrankEinstein. <https://www.tech4goodawards.com/finalist/frankeinstein/>. 2021 (older).
27. Devpost, ScrapTech. <https://devpost.com/software/scraptech>. started 2026-03-28.
28. Devpost, Ai-FixIT. <https://devpost.com/software/ai-fixit>. started 2026-02-22.
29. Devpost, eWasteBeGone. <https://devpost.com/software/ewastebegone>. started 2025-03-09.
30. Devpost, The Graveyard of Forgotten Tech. <https://devpost.com/software/the-graveyard-of-forgotten-tech>. started 2025-12-05.
31. Devpost, Physical Studio Code. <https://devpost.com/software/physical-studio-code-bghfx9>. started 2026-10-17.
32. Devpost, CADEX. <https://devpost.com/software/cadex>. started 2026-09-19.
33. Devpost, CADEX. <https://devpost.com/software/cadex>. started 2026-09-19.
34. Devpost, The Afterlife Compiler. <https://devpost.com/software/the-afterlife-compiler>. started 2026-10-27.
35. Devpost, teardown-to-manual. <https://devpost.com/software/teardown-to-manual>. started 2026-11-07.
36. Devpost, Anastylos. <https://devpost.com/software/anastylos>. started 2026-11-06.
37. Devpost, Upcycle AI. <https://devpost.com/software/upcycle-ai>. started 2025-10-19.
38. Devpost, Upcycle AI. <https://devpost.com/software/upcycle-ai>. started 2025-10-19.
39. Devpost, EasyPiece-y. <https://devpost.com/software/easypeice-y>. started 2026-10-03.
40. Devpost, Upcycle Wizard. <https://devpost.com/software/upcycle-wizard>. started 2025-06-29.
41. lablab, MacGyver Classroom. <https://lablab.build/submissions/a27hnqyz0rg8ra0425ftgmwq>. created 2026-05-17.
42. lablab, MacGyver Classroom. <https://lablab.build/submissions/a27hnqyz0rg8ra0425ftgmwq>. created 2026-05-17.
43. lablab, Second Life: Your AI Repair & Reuse Companion. <https://lablab.build/submissions/zo84ltioy3trym3wq7o4jegm>. created 2026-07-07.
44. Devpost, teardown-to-manual. <https://devpost.com/software/teardown-to-manual>. started 2026-11-07.
45. GitHub, AvaLovelace1/BrickGPT. <https://github.com/AvaLovelace1/BrickGPT>. accessed 2026-11-08.
46. arXiv 2508.03699, Text2VR. <https://arxiv.org/html/2508.03699v1>. 2025-08.
47. arXiv 2502.10090, Manual2Skill. <https://arxiv.org/html/2502.10090v2>. 2025 (RSS 2025).
48. arXiv 2302.01881, IKEA-Manual. <https://arxiv.org/abs/2302.01881>. 2023-02 (NeurIPS 2022; older).
49. arXiv 2510.17576, LLM ensemble disassembly planning. <https://arxiv.org/html/2510.17576>. 2025-10-20.
50. Hackaday, ecoEDA. <https://hackaday.com/2023/10/28/ecoeda-integrates-your-junk-bin-into-your-designs>. 2023-10-28 (older).
51. GitHub, ahujasid/blender-mcp README. <https://github.com/ahujasid/blender-mcp>. accessed 2026-11-08.
52. Devpost, The Afterlife Compiler. <https://devpost.com/software/the-afterlife-compiler>. started 2026-10-27.
53. Devpost, EasyPiece-y. <https://devpost.com/software/easypeice-y>. started 2026-10-03.
54. Kiro blog, This is Kiroween. <https://kiro.dev/blog/kiroween-2025/>. 2025 edition; no date shown.
55. Kiro blog, This is Kiroween. <https://kiro.dev/blog/kiroween-2025/>. 2025 edition; no date shown.
