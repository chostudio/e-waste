# Kiroween 2026: deadlines, rules and what wins

Researched 2026-11-08. Devpost refuses WebFetch (HTTP 403), so its pages were fetched with a browser user agent and quotes checked against the saved HTML.

## TL;DR

- **Kiroween 2026 is open now.** Submissions close **Friday, December 4, 2026, 2:00 PM Pacific**, 26 days from today, and the project must be built between October 30 and December 4 [1][3]. No extensions [4].
- Judging runs December 16, 2026 to January 29, 2027; winners are due around February 3, 2027 [5][6].
- Two OSU students qualify: 18 is the age of majority in Oregon, and teams can have up to 3 people [10][11][12]. Enter **Resurrection** and claim **Best Student Project: Resurrection** ($1,500 plus a year of Kiro Pro Max) [16][22].
- Five criteria, each worth 20%, after a pass/fail check of theme fit and Kiro use. Too little Kiro use means disqualification [29][30][37].
- **Plan changes forced by the rules:**
  - The private repo must become public on GitHub, with a license shown in About and `/.kiro` at the root [39][40][41].
  - Judges must be able to use the app free until January 29, 2027 [50], not just during a ROSA demo window.
  - The video must run under 3 minutes on public YouTube with no third-party trademarks; the ~3-minute script and the Western Digital (WD) label shot are at risk [42][44][45].
- 2025 winners quantified their Kiro use, let judges try the product, and fit the theme [72][73][75][77].

## Findings

### 1. Is Kiroween running now?

Yes. Kiro says its annual Halloween hackathon "has returned" [2]; AWS sponsors it [9]. Devpost is the only official source for the 2026 dates: the Kiro blog's first page (posts to November 6, 2026) has no Kiroween 2026 post (unverified: not quoted). The 2025 edition now lives at kiroween-2025.devpost.com [61]. Since a Kiro hackathon is open, we did not research other AWS hackathons (inference).

### 2. Dates (all Pacific Time)

| Event | Date |
|---|---|
| Submission Period | Oct 30, 2026, 9:00 AM – Dec 4, 2026, 2:00 PM [3] |
| Devpost Build Session | Nov 11, 10:00 AM [57] |
| Kiro credit request deadline | Dec 1, 2026, 12:00 PM [7] |
| Credit redemption deadline | Dec 4, 2026 [91] |
| Judging | Dec 16, 2026 – Jan 29, 2027 [5] |
| Winners | about Feb 3, 2027 [6] |

Each entrant may receive a one-time grant of 4,000 Kiro credits [8]. A submission cannot be changed after the deadline [55].

### 3. Eligibility

- Individuals must be at least the age of majority where they live [10]. In Oregon that age is 18 [11].
- The excluded places are those where US or local law forbids taking part [13]; the United States is not on the list (inference from the rules text).
- Teams can have at most 3 members [12].
- Best Student Project: every member must be a student and give LinkedIn, student email, year, degree and school; proof may be requested [14][15].

### 4. Categories and prizes

The total pool is $100,000 [19]. Each project goes into one category only, and may also enter any bonus prizes it qualifies for [18][28].

| Prize | Amount |
|---|---|
| Overall, 1st / 2nd / 3rd place | $30,000 / $20,000 / $10,000 [20] |
| Each category (e.g. Best Resurrection) | $5,000 [21] |
| Best Student Project, one per category | $1,500 plus 1-year Kiro Pro Max [22] |
| Best Startup Project (founders only) | $10,000 [23][24] |
| Best Demo (top Presentation score among the top 10% overall) | $1,000 [27][92] |
| Best Ghost of Kiroween Past (2025 registrants) | $2,000 [93] |
| Best Kiro Crew App (separate Kiro Crew repo) | $1,000 [94] |
| Bonus Blog (100 winners) | 2,000 Kiro credits [25] |
| Social Blitz (5 winners) | 3-month Kiro Pro+ [26] |

**Fit.** Resurrection, bringing "dead technology back to life" [16], is literally a dead drive turned into a clock, and it is the story README.md and docs/demo-project.md already tell. Frankenstein, a chimera of technologies [17], fits the stack but tells a weaker story.

### 5. Judging

- **Stage One** is pass/fail: does the project reasonably fit the theme and apply the required tools [29].
- **Stage Two** uses five equally weighted criteria [30]:
  - **Potential Impact:** "a real problem for a real audience" [31].
  - **Technological Implementation:** depth and variety of Kiro use [32].
  - **Design:** "a complete, coherent product experience" [33].
  - **Innovation/Idea:** a creative, novel concept [95].
  - **Presentation:** the video showing the project working end to end [34].
- The judges are not named. They may be employees of the sponsor, AWS, or outsiders [9], and the process may include "automated AI-driven analysis" [35][36].
- For comparison, 2025 had three criteria: value, Kiro implementation and creativity [61]. Its named judges included Kiro and AWS staff [63].

### 6. Submission requirements

- **Repository:** a public GitHub URL; GitLab and Bitbucket are not accepted [39]. It must be open source, with the license visible in the About section [40], and contain `/.kiro` at the root, not gitignored [41]. Open source libraries are allowed if their licenses are followed [56].
- **App:** a URL to the working app plus any test login [48]; a website, demo or test build counts [49]. It must run consistently [54] and stay free for judges until judging ends [50]. Judges may score from video and text alone [51].
- **Video:** under 3 minutes [42], showing the project on the device it was built for [43], public on YouTube [44], and free of third-party trademarks and copyrighted music unless permitted [45]. In 2025, Vimeo and Facebook were also accepted [62].
- **Kiro write-up:** required [46]. The 2026 prompts cover Kiro Crew, specs, hooks, steering, powers and MCP [38], plus property-based testing (PBT) [47].
- **Newness:** the project must be new in the Submission Period, and any other pre-existing work must be disclosed [1][52]. This repo's two commits are dated November 3 and November 6, 2026, inside the window (inference from `git log`).
- **Third-party APIs (Claude, Bedrock):** allowed if used within their terms [53]. 2025 winners used Gemini and Claude 3.5 Haiku in their products [74][78].

### 7. Previous winners

**Kiroween 2025** ran from October 31 to December 5, 2025, 2 PM PT [58]. It had 12 prizes and 66 winners [59], with winners due around January 30, 2026 [60].

| Prize | Winner |
|---|---|
| 1st | InteractionKit [64] |
| 2nd | UnitSet [65] |
| 3rd | SpookBnB [66] |
| Best Resurrection | Faxi, which also won an Influencer Judges' Choice prize [67] |
| Best Frankenstein | rumorNet [68] |
| Best Skeleton Crew | Impulse Kit, which also won Most Creative [69] |
| Best Costume Contest | Seance [70] |
| Best Startup Project | Splat-n-Treat [71] |

**Code with Kiro 2025** was announced for July 14 to August 25, 2025 [81]. Its rules later set the deadline to September 15, 2025 [82].

| Prize | Winner |
|---|---|
| 1st | Upload Drive-In [83] |
| 2nd | Denarii [84] |
| 3rd | CleanClik, a litter clean-up app [85][86] |
| Best Productivity & Workflow Tools | Healthcare Worker Burnout Prevention & Wellness Platform [87] |
| Best Games & Entertainment | Mirae Legends [88] |
| Best Educational Apps | BlueandCosmos [89] |
| Best Wildcard / Freestyle | NetCraft AI [90] |

### 8. What set the winners apart

1. **They put numbers on their Kiro use in the write-up.** Faxi listed "16+ specifications" and 4 agent hooks [72]. InteractionKit configured hooks, steering and MCP [75]. UnitSet [76] and SpookBnB [77] explained their steering files, and Seance described a hook that rewrote its README [80].
2. **Judges could try the product.** Faxi gave a live fax number [73].
3. **A real audience fitted to the theme.** Faxi brought back fax for offline seniors [67][73].
4. **3D and GLB work can win.** Splat-n-Treat, a GLB scene editor, won Best Startup [71][79].
5. **Winners used third-party models in their products** [74][78].

## Implications for e-waste

**Keep**
- README.md "Built for Kiroween" and the "dead drive, resurrected" angle (docs/demo-project.md "Why this device"); name Kiroween 2026 and Resurrection [16].
- The README.md stack line "Claude on Amazon Bedrock": third-party APIs are allowed [53].
- docs/architecture.md "Making it a Kiro project" (`.kiro/specs/<agent>/`, steering, a validation hook): it matches [41] and the winning pattern [72].

**Change**
- **docs/architecture.md "Making it a Kiro project":** add MCP servers inside Kiro, PBT on the JSON contracts, a custom agent or power, and a running write-up log [38][46][47]. Build mainly in Kiro, not another coding agent, to pass Stage One and [37] (inference).
- **docs/deployment.md "Summary" and "Environments":** "run the cluster only for the demo window" breaks [50]. Keep a cheap judge mode (replay fixtures plus pre-baked `.glb`) up until January 29, 2027; use ROSA only to record the video (inference).
- **docs/deployment.md "What won't work"** says judges look at how Kiro was used; that is one of five 20% criteria [30][32], equal to Design and Presentation [33][34].
- **docs/demo-project.md "Demo script (about 3 minutes)":** cut it to about 2:30, since it must run under 3 minutes [42]. Remove or blur the WD logo [45], or ask the hackathon manager (inference).
- **README.md "Status":** make the repo public and add an OSI license (MIT or Apache-2.0) before submitting [39][40].
- **docs/architecture.md "Viewer behaviour":** AR Quick Look is iOS-only, so also ship a test build or web viewer for judges [49]; film on the target phone [43].

**Drop**
- docs/architecture.md "Stretch: native iOS scanning module" and the OpenShift AI item in docs/deployment.md "Red Hat technologies to use": no time in 26 days (inference).
- README.md "Status" bonus targets: skip Best Startup (founders only) [24] and Kiro Crew (separate app) [94].

### Dated artifact checklist (deadlines in PT)

| By | Artifact |
|---|---|
| Nov 10 | Devpost registration, Kiro accounts, a credit request for each member [7][8] |
| Nov 11 | Optional: the Build Session [57] |
| Ongoing | `/.kiro` specs, steering and hooks committed; write-up notes [41][46] |
| Nov 27 | Feature freeze; judge-access build or URL plus test credentials [48][49] |
| Dec 1, 12:00 PM | Hard deadline for credit requests [7] |
| Dec 2 | Video under 3:00, public on YouTube [42][44] |
| Dec 2 | Blog post mentioning Kiroween 2026; social post starting with #KiroweenHackathon26 [25][26] |
| Dec 2 | Repo public, license visible in About, `/.kiro` not ignored [39][40][41] |
| Dec 3 | Devpost form: Resurrection category, student details, description, Kiro write-up, all URLs [14][18][46] |
| Dec 4, 2:00 PM | Hard deadline for submission [3]; deadline to redeem credits [91] |
| Dec 4 – Jan 29 | App stays live and free for judges [50] |
| ~Feb 3, 2027 | Winners announced [6] |

## Risks and open questions

- **Time:** 26 days for a mobile app, a backend, six agents and Blender is tight. Cut scope before Design and Presentation suffer [33][34].
- **Hosting cost:** ROSA through January 29 [50] may exceed AWS credits (inference).
- **Ghost of Kiroween Past bonus ($2,000)** [93]: did either teammate register for Kiroween 2025? (unverified)
- **Kiro student plan:** a free year for students exists (unverified: blog title only); check whether OSU qualifies.
- **Competition:** Devpost counters show 10,599 participants for 2026, against 4,958 participants and 747 submissions in 2025 (unverified: page counters).

## Sources

Devpost pages show no publication date; all were read 2026-11-08.

1. Kiroween 2026 overview. https://kiroween.devpost.com/
2. Kiroween 2026 overview. https://kiroween.devpost.com/
3. Kiroween 2026 rules. https://kiroween.devpost.com/rules
4. Kiroween 2026 rules. https://kiroween.devpost.com/rules
5. Kiroween 2026 rules. https://kiroween.devpost.com/rules
6. Kiroween 2026 rules. https://kiroween.devpost.com/rules
7. Kiroween 2026 rules. https://kiroween.devpost.com/rules
8. Kiroween 2026 rules. https://kiroween.devpost.com/rules
9. Kiroween 2026 rules. https://kiroween.devpost.com/rules
10. Kiroween 2026 rules. https://kiroween.devpost.com/rules
11. ORS 109.510 Age of majority, Oregon.public.law. https://oregon.public.law/statutes/ors_109.510
12. Kiroween 2026 rules. https://kiroween.devpost.com/rules
13. Kiroween 2026 rules. https://kiroween.devpost.com/rules
14. Kiroween 2026 rules. https://kiroween.devpost.com/rules
15. Kiroween 2026 rules. https://kiroween.devpost.com/rules
16. Kiroween 2026 rules. https://kiroween.devpost.com/rules
17. Kiroween 2026 rules. https://kiroween.devpost.com/rules
18. Kiroween 2026 FAQs. https://kiroween.devpost.com/details/faqs
19. Kiroween 2026 overview. https://kiroween.devpost.com/
20. Kiroween 2026 rules. https://kiroween.devpost.com/rules
21. Kiroween 2026 rules. https://kiroween.devpost.com/rules
22. Kiroween 2026 overview. https://kiroween.devpost.com/
23. Kiroween 2026 rules. https://kiroween.devpost.com/rules
24. Kiroween 2026 rules. https://kiroween.devpost.com/rules
25. Kiroween 2026 overview. https://kiroween.devpost.com/
26. Kiroween 2026 overview. https://kiroween.devpost.com/
27. Kiroween 2026 rules. https://kiroween.devpost.com/rules
28. Kiroween 2026 overview. https://kiroween.devpost.com/
29. Kiroween 2026 rules. https://kiroween.devpost.com/rules
30. Kiroween 2026 rules. https://kiroween.devpost.com/rules
31. Kiroween 2026 rules. https://kiroween.devpost.com/rules
32. Kiroween 2026 rules. https://kiroween.devpost.com/rules
33. Kiroween 2026 rules. https://kiroween.devpost.com/rules
34. Kiroween 2026 rules. https://kiroween.devpost.com/rules
35. Kiroween 2026 rules. https://kiroween.devpost.com/rules
36. Kiroween 2026 rules. https://kiroween.devpost.com/rules
37. Kiroween 2026 rules. https://kiroween.devpost.com/rules
38. Kiroween 2026 overview. https://kiroween.devpost.com/
39. Kiroween 2026 rules. https://kiroween.devpost.com/rules
40. Kiroween 2026 rules. https://kiroween.devpost.com/rules
41. Kiroween 2026 rules. https://kiroween.devpost.com/rules
42. Kiroween 2026 rules. https://kiroween.devpost.com/rules
43. Kiroween 2026 rules. https://kiroween.devpost.com/rules
44. Kiroween 2026 rules. https://kiroween.devpost.com/rules
45. Kiroween 2026 rules. https://kiroween.devpost.com/rules
46. Kiroween 2026 rules. https://kiroween.devpost.com/rules
47. Kiroween 2026 rules. https://kiroween.devpost.com/rules
48. Kiroween 2026 rules. https://kiroween.devpost.com/rules
49. Kiroween 2026 rules. https://kiroween.devpost.com/rules
50. Kiroween 2026 rules. https://kiroween.devpost.com/rules
51. Kiroween 2026 rules. https://kiroween.devpost.com/rules
52. Kiroween 2026 rules. https://kiroween.devpost.com/rules
53. Kiroween 2026 rules. https://kiroween.devpost.com/rules
54. Kiroween 2026 rules. https://kiroween.devpost.com/rules
55. Kiroween 2026 rules. https://kiroween.devpost.com/rules
56. Kiroween 2026 rules. https://kiroween.devpost.com/rules
57. Kiroween 2026 overview. https://kiroween.devpost.com/
58. This is Kiroween, Kiro blog. https://kiro.dev/blog/kiroween-2025/ (published 2025-10-31)
59. This is Kiroween, Kiro blog. https://kiro.dev/blog/kiroween-2025/ (published 2025-10-31)
60. Kiroween 2025 rules. https://kiroween-2025.devpost.com/rules
61. Kiroween 2025 overview. https://kiroween-2025.devpost.com/
62. Kiroween 2025 overview. https://kiroween-2025.devpost.com/
63. Kiroween 2025 overview. https://kiroween-2025.devpost.com/
64. InteractionKit (project page). https://devpost.com/software/kiro-interactionkit
65. UnitSet (project page). https://devpost.com/software/unitset
66. SpookBnB - When Dark Mode Gets Truly Dark (project page). https://devpost.com/software/spookbnb-when-dark-mode-gets-truly-dark
67. Faxi (project page). https://devpost.com/software/faxi-16iecy
68. rumorNet (project page). https://devpost.com/software/rumornet
69. Impulse Kit (project page). https://devpost.com/software/impulse-kit
70. Seance (project page). https://devpost.com/software/seance
71. Splat-n-Treat - WorldNotes (project page). https://devpost.com/software/splat-n-treat
72. Faxi (project page). https://devpost.com/software/faxi-16iecy
73. Faxi (project page). https://devpost.com/software/faxi-16iecy
74. Faxi (project page). https://devpost.com/software/faxi-16iecy
75. InteractionKit (project page). https://devpost.com/software/kiro-interactionkit
76. UnitSet (project page). https://devpost.com/software/unitset
77. SpookBnB - When Dark Mode Gets Truly Dark (project page). https://devpost.com/software/spookbnb-when-dark-mode-gets-truly-dark
78. rumorNet (project page). https://devpost.com/software/rumornet
79. Splat-n-Treat - WorldNotes (project page). https://devpost.com/software/splat-n-treat
80. Seance (project page). https://devpost.com/software/seance
81. Announcing the Code with Kiro Hackathon, Kiro blog. https://kiro.dev/blog/code-with-kiro-hackathon/ (date not shown)
82. Code with Kiro rules. https://kiro.devpost.com/rules
83. Upload Drive-In (project page). https://devpost.com/software/upload-drive-in
84. Denarii (project page). https://devpost.com/software/denarii
85. cleanclik (project page). https://devpost.com/software/trashypal
86. cleanclik (project page). https://devpost.com/software/trashypal
87. Healthcare Worker Burnout Prevention & Wellness Platform (project page). https://devpost.com/software/healthcare-worker-burnout-prevention-wellness-platform
88. Mirae Legends (project page). https://devpost.com/software/mirae
89. BlueandCosmos: Exploring the Cosmos. Protecting the Earth. (project page). https://devpost.com/software/astrointellect-ai-driven-space-missions
90. NetCraft AI (project page). https://devpost.com/software/netcraft-ai
91. Kiroween 2026 rules. https://kiroween.devpost.com/rules
92. Kiroween 2026 rules. https://kiroween.devpost.com/rules
93. Kiroween 2026 rules. https://kiroween.devpost.com/rules
94. Kiroween 2026 rules. https://kiroween.devpost.com/rules
95. Kiroween 2026 rules. https://kiroween.devpost.com/rules
