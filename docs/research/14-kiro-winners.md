# What Kiro hackathon winners put in `.kiro`, and how to spend our credits

Lane 14, round 2, read 2026-11-08. Repo contents: GitHub API tree listings. Video lengths: YouTube's `lengthSeconds` field (unverified).

## TL;DR

- **Volume did not decide.** InteractionKit took 1st with 2 specs, 5 steering files and 3 hooks [1][2]; Upload Drive-In had 39 specs [3]. Winning write-ups led with counts [4][5][6].
- **Copy three patterns:** a spec-traceability check (requirements to properties to tasks) [7]; a steering rule against "specification gaming" [8]; Context7 MCP against invented library calls [9][10].
- **Every 2025 hook we opened is an `askAgent` hook in the old `.kiro.hook` format** [11][12][13]. Agent-prompt hooks spend credits; shell-command hooks do not [14].
- **PBT is open ground.** InteractionKit and Type To Death specify PBT only in design docs [15][16]; only rumorNet and Splat-n-Treat committed property tests [17][18]. No public winner repo has custom agents or powers (inference from listings).
- **Credits:** prompts, spec refinement, task runs and agent hooks cost credits [19]; hand-written steering, command hooks and MCP config do not. Model choice moves cost 40-fold, from Qwen3 Coder Next at 0.05x to Opus 5.5 at 2x [20][21].
- **Other AI tools:** the rules and FAQ are silent. They require building with Kiro and disqualify "insufficient use" [22][23].
- **Videos:** the top three ran 2:52 to 3:00 (unverified); judges need not watch past 3:00 [24].

## Findings

### Patterns across the 2025 winners

- **Counts lead.** Faxi: "16+ specs, 4 hooks, and multiple MCP servers" [4]. UnitSet: 21+ specs and 9 hooks [5][25]. Healthcare Burnout: "10 detailed technical requirements" [26]. Splat-n-Treat named its Kiro section after the judging criterion [27].
- **One spec line as the story.** Faxi, Best Resurrection (our category), quotes the EARS line that set its architecture [28].
- **Many claims cannot be checked.** UnitSet, Faxi, Seance and Zombie Blaster have no public repo (unverified: 404 or no link). Upload Drive-In's 2026 cleanup commit removed `.kiro/` [29].
- **Hooks automate integration and docs:** gesture wiring [30], test and README sync [31], README rewrites [32], comment cleanup on save [33].
- **Steering as guardrails.** Seance's rule blocks unasked edits [34]; rumorNet bans gaming the spec [8]. UnitSet turned Context7 docs into steering [10].
- **Spec where it fits, vibe where it doesn't.** rumorNet found specs worked for the UI, not fuzzy agent logic [35]. Impulse Kit began from one skeleton spec [36]; BlueKai's design became 25 steps [37].
- **Speed:** 18 days [38]; a 60-minute split [39]; weeks, not months [40].

### Videos

| Project | Length (unverified) | Notes |
|---|---|---|
| InteractionKit / SpookBnB / Faxi | 2:52 / 3:00 / 2:59 | |
| rumorNet | 3:42 | over the limit; still won |
| Impulse Kit / Type To Death / BlueKai | 2:45 / 2:31 / 2:31 | |
| Upload Drive-In | 1:56 | chapters: problem 0:08, product 0:16, Kiro 0:38 [41] |
| Denarii | 3:34 | shows specs and agent hooks [42] |
| UnitSet, Seance, Mirae | private | |

### Official examples

- **`kirodotdev/spirit-of-kiro`:** the `product.md`, `tech.md`, `structure.md` steering trio [43]; MIT-0 [44].
- **`aws-samples/sample-kiro-cost-analyzer`:** a Kiro credit analyser [45] with 38 specs [46] and numbered EARS criteria [47]; MIT-0 [48]. Our best spec template.
- **`kirodotdev/powers`:** the power catalog and a `power-builder` plugin [49]; no license shown (unverified), so link only. A power can live in a repo folder [50].
- **Kiro docs:** copyable hook templates [51]. MIT winner repos: InteractionKit, rumorNet, Type To Death [52][53][54].

### Credit economics

- **Costs credits:** vibe and spec prompts, spec refinement, task execution, agent hooks [19]. A spec task usually costs more than 1 credit [55]; cost scales with request size [56].
- **Free:** shell-command hooks [14] and powers [57]. Hand-written steering, specs, `mcp.json` and agent files run no agent (inference).
- **Hidden cost:** five MCP servers can fill 40% of the context before the first prompt [58]; always-on steering adds tokens too (inference).
- **Multipliers:** Opus 5.5 2x [21]; Haiku 5.5 0.06x and Qwen3 Coder Next 0.05x [20]. Qwen3 Coder Next is on the Free tier [59][60]. Lower reasoning effort costs less [61].
- **Grant:** 4,000 credits per entrant [62]; request by 1 December noon PT [63], allow 48 business hours [64]; they expire 31 December [65].
- **Trial:** a first Pro upgrade is free until the 1st [66] and adds 500 trial credits [67], usable on Free only for Free-tier models [68].
- **Measure:** the dashboard updates within 5 minutes [69]. Kiro publishes no per-task figure (inference).

### Other AI tools

The 2026 rules, FAQ and overview never mention other AI coding assistants (searched for "AI tool", "Cursor", "Copilot", "Claude", "ChatGPT"). They require building with Kiro and disqualify insufficient use [22][23]. Kiro's pricing page forbids only the reverse, running a Kiro subscription through outside harnesses [70]. Winners named other tools openly [71][72]; Type To Death's "Claude" may mean Claude inside Kiro (inference).

## Winner .kiro table

Counts come from the tree listing in the repo cell; "claimed" means write-up only.

| Project | Prize | Repo | Specs | Steering | Hooks and format | MCP | PBT | Agents / powers | Write-up line |
|---|---|---|---|---|---|---|---|---|---|
| InteractionKit | KW25 1st [1] | github.com/Harpita-P/Kiro-InteractionKit [2] | 2 | 5: product, tech, structure, game-development, testing | 3 `.kiro.hook`, askAgent on edit [11] | Context7 [9] | design only [15] | none | three hooks [30] |
| UnitSet | KW25 2nd [73] | repo not public | 21+ claimed [5] | 15 claimed | 9 claimed [25] | 4 claimed | unknown | none stated | Context7 into steering [10] |
| SpookBnB | KW25 3rd [74] | github.com/Abel1011/SpookBnB [75] | 1 [76] | 3 foundation | 1 `.kiro.hook`, askAgent on save [12] | empty `mcp.json` | design heading (unverified) | none | Spanish-comment hook [33] |
| Faxi | Best Resurrection, Influencer [77] | repo not public | 16+ claimed [78] | claimed | 4 claimed [4] | several, incl. custom, claimed | unknown | none stated | EARS line [28] |
| rumorNet | Best Frankenstein [79] | github.com/madsift/rumornet [17] | 3 | 8, incl. no-specification-gaming | 1 `.kiro.hook`, askAgent | Filesystem, Git [80] | yes, Hypothesis | none | specs for UI [35] |
| Impulse Kit | Skeleton Crew, Most Creative [81] | github.com/nightowl2626/go-no-go [82] | 3 | 3 foundation | 0 | none | no | none | skeleton spec [36] |
| Seance | Costume Contest [83] | repo not public | unknown | code-policy rule [34] | README hook [32] | unknown | unknown | none stated | credits drove choice [84] |
| Splat-n-Treat | Best Startup [85] | github.com/yosun/splat_n_treat [18] | 3 | 3 foundation | 1 `.kiro.hook`, askAgent | none in repo | yes, fast-check | none | 60-minute split [39] |
| BlueKai | Influencer [86] | github.com/kevinl95/BlueKai [87] | 2 | 0 | 0 | none | no | none | 25 steps [37] |
| Type To Death | Social Blitz [88] | github.com/BlackWolf0x/type-to-death [89] | 29 | 8 | 1 `.kiro.hook`, askAgent, traceability [13] | Convex | design only [16] | none | 18 days [38] |
| Zombie Blaster | Social Blitz [90] | repo not public | claimed | claimed | claimed | claimed | unknown | none stated | all 5 features [6] |
| Upload Drive-In | CwK 1st [91] | github.com/johnfmorton/upload-drive-in; `.kiro` deleted [29] | 39 [3] | 9 | 1 `.kiro.hook` | none | no | none | weeks, not months [40] |
| Denarii | CwK 2nd [92] | github.com/OracleOfAggieland/denarii-mvp [93] | 5 | 1 | 2 `.kiro.hook` | none | no | none | test and README sync [31] |
| CleanClik | CwK 3rd [94] | github.com/manuu-r/cleanclik [95] | 0 | 5 | 0 | none | no | none | "almost exclusively" Kiro [96] |
| Healthcare Burnout | CwK Productivity [97] | github.com/amishra06/healthcare-burnout-platform [98] | 1 | 0 | 0 | none | no | none | 10 requirements [26] |
| Mirae Legends | CwK Games [99] | github.com/RuntimeRenegade/mirae [100] | 1 | 0 | 0 | none | no | none | none |
| NetCraft AI | CwK Wildcard [101] | repo not public | unknown | unknown | unknown | unknown | unknown | unknown | none |
| BlueandCosmos | CwK Educational [102] | repo not public | claimed [103] | unknown | claimed | unknown | unknown | unknown | GitHub Actions [103] |

## Implications for e-waste

### Copy

1. **Traceability as a free command hook.** Re-implement Type To Death's idea [7] as a script that matches requirement ids to properties and tasks, run by a v1 `PostFileSave` command hook on `.kiro/specs/**` (schema in 02-kiro.md). Keep one manual agent hook for the video.
2. **"No fake tests" steering**, adapted from rumorNet (MIT, credit it) [8], as `fileMatch` on `tests/**` and `agents/**`.
3. **Context7 MCP** for Three.js, Django and Blender APIs [9]; keep the server list short [58].
4. **Spec shape from the MIT-0 cost analyser:** glossary, user stories, numbered EARS criteria [47].
5. **Committed, running property tests**, which only two winners had [17][18]; answer the PBT prompt with a real counterexample [104].
6. **One EARS line that shaped the design** [28]; our candidate is the Ideator's closed-world rule (inference).

### Skip

- The `.kiro.hook` format and agent hooks on every save [12][14].
- Spec volume for its own sake: 1st place had 2 specs [2].
- Unverifiable claims: keep `.kiro` public and never delete it [29].
- Videos over 3:00 [24].

### Credit budget (about 8,000 hackathon credits plus 50 free a month each)

All shares are proposals (inference); recalibrate on day 2 from the dashboard [69].

| Bucket | Credits | Rule |
|---|---|---|
| Spec generation, refinement, Analyze Requirements (about 10 specs) | 1,200 | Auto; Opus only for the safety-gate and scene-plan designs [21] |
| Spec task execution | 4,000 | Auto; Qwen3 Coder Next or Haiku 5.5 for fixtures and boilerplate [20] |
| Vibe spikes and debugging | 1,200 | low reasoning effort for small fixes [61] |
| Agent hooks, custom-agent and MCP demos | 600 | manual or rare triggers only |
| Reserve | 1,000 | release after 27 November |

**Zero credits:** steering, v1 command hooks (contract check, tests, PBT run, traceability, usage log), `mcp.json`, custom-agent files, a power folder, write-up and video [14][57].

**Low-credit teammate:** request the 4,000 now [63][64]. Meanwhile, own the zero-credit work and spend the 50 free credits on Qwen3 Coder Next, about 20 times the Auto work [20][59]. Option: a first Pro upgrade adds 500 trial plus prorated credits, free for November [66][67]; whether downgrading before 1 December avoids a December bill is unverified [105].

### Write-up outline

Modeled on UnitSet, Faxi and Splat-n-Treat [25][4][27]:

1. **Kiro by the numbers:** specs, steering by inclusion mode, hooks (command vs agent), MCP servers, custom agents, powers, PBT properties, counterexamples, credits used.
2. **Specs:** one per agent contract; the EARS line; where we chose vibe, and why [35].
3. **Steering:** inclusion strategy; the rule that changed agent behaviour most [34].
4. **Hooks:** trigger, action type, what each caught.
5. **MCP and powers:** what each made possible [106].
6. **PBT:** requirement, property, counterexample, fix [104].
7. **Custom agents and surfaces:** which agent ran in which Kiro app [107].
8. **What failed:** one honest story.
9. **Credits:** where they went.

## Risks and open questions

- Can hackathon credits on a Free account buy paid-tier models? Trial credits cannot [68]; hackathon credits are unverified.
- The rules do not address other coding agents [22]; ask the hackathon manager before any visible use (inference).
- Nobody watched the video openings (captions came back empty); watch the top four, about 12 minutes.
- The SpookBnB and Impulse Kit repos were matched through their demo URLs, Denarii through its video description [108] (inference).

## Sources

1. Devpost: InteractionKit. https://devpost.com/software/kiro-interactionkit
2. Tree: Kiro-InteractionKit. https://api.github.com/repos/Harpita-P/Kiro-InteractionKit/git/trees/main?recursive=1
3. Tree: upload-drive-in (before cleanup). https://api.github.com/repos/johnfmorton/upload-drive-in/git/trees/0b212126543c62ea8b4f1c27d232e6d1a1e70b14?recursive=1
4. Devpost: Faxi. https://devpost.com/software/faxi-16iecy
5. Devpost: UnitSet. https://devpost.com/software/unitset
6. Devpost: Zombie Blaster. https://devpost.com/software/zombie-blaster
7. GitHub: type-to-death spec-traceability-check.kiro.hook. https://raw.githubusercontent.com/BlackWolf0x/type-to-death/main/.kiro/hooks/spec-traceability-check.kiro.hook
8. GitHub: rumorNet no-specification-gaming.md. https://raw.githubusercontent.com/madsift/rumornet/main/.kiro/steering/no-specification-gaming.md
9. Devpost: InteractionKit. https://devpost.com/software/kiro-interactionkit
10. Devpost: UnitSet. https://devpost.com/software/unitset
11. GitHub: InteractionKit auto-integrate-hand-gesture.kiro.hook. https://raw.githubusercontent.com/Harpita-P/Kiro-InteractionKit/main/.kiro/hooks/auto-integrate-hand-gesture.kiro.hook
12. GitHub: SpookBnB code-cleanup-on-save.kiro.hook. https://raw.githubusercontent.com/Abel1011/SpookBnB/main/.kiro/hooks/code-cleanup-on-save.kiro.hook
13. GitHub: type-to-death spec-traceability-check.kiro.hook. https://raw.githubusercontent.com/BlackWolf0x/type-to-death/main/.kiro/hooks/spec-traceability-check.kiro.hook
14. Kiro docs: Hook actions. https://kiro.dev/docs/hooks/actions.md
15. GitHub: InteractionKit holo-board design.md. https://raw.githubusercontent.com/Harpita-P/Kiro-InteractionKit/main/.kiro/specs/holo-board/design.md
16. GitHub: type-to-death react-typing-game design.md. https://raw.githubusercontent.com/BlackWolf0x/type-to-death/main/.kiro/specs/react-typing-game/design.md
17. Tree: rumornet. https://api.github.com/repos/madsift/rumornet/git/trees/main?recursive=1
18. Tree: splat_n_treat. https://api.github.com/repos/yosun/splat_n_treat/git/trees/main?recursive=1
19. Kiro: Pricing. https://kiro.dev/pricing/
20. Kiro docs: Models. https://kiro.dev/docs/models.md
21. Kiro docs: Models. https://kiro.dev/docs/models.md
22. Kiroween 2026 rules. https://kiroween.devpost.com/rules
23. Kiroween 2026 FAQs. https://kiroween.devpost.com/details/faqs
24. Kiroween 2026 FAQs. https://kiroween.devpost.com/details/faqs
25. Devpost: UnitSet. https://devpost.com/software/unitset
26. Devpost: Healthcare Burnout Platform. https://devpost.com/software/healthcare-worker-burnout-prevention-wellness-platform
27. Devpost: Splat-n-Treat. https://devpost.com/software/splat-n-treat
28. Devpost: Faxi. https://devpost.com/software/faxi-16iecy
29. Commit e9f85dc. https://api.github.com/repos/johnfmorton/upload-drive-in/commits/e9f85dc8daf04943af8dad0c576708fa9c5a93c1
30. Devpost: InteractionKit. https://devpost.com/software/kiro-interactionkit
31. Devpost: Denarii. https://devpost.com/software/denarii
32. Devpost: Seance. https://devpost.com/software/seance
33. Devpost: SpookBnB. https://devpost.com/software/spookbnb-when-dark-mode-gets-truly-dark
34. Devpost: Seance. https://devpost.com/software/seance
35. Devpost: rumorNet. https://devpost.com/software/rumornet
36. Devpost: Impulse Kit. https://devpost.com/software/impulse-kit
37. Devpost: BlueKai. https://devpost.com/software/bluekai-bluesky-on-a-flip-phone
38. Devpost: Type To Death. https://devpost.com/software/type-to-death
39. Devpost: Splat-n-Treat. https://devpost.com/software/splat-n-treat
40. Devpost: Upload Drive-In. https://devpost.com/software/upload-drive-in
41. YouTube: Upload Drive-In video. https://www.youtube.com/watch?v=0_ULZ8y_Dkc
42. YouTube: Denarii video. https://www.youtube.com/watch?v=hZZlu-Ml3dc
43. Tree: spirit-of-kiro. https://api.github.com/repos/kirodotdev/spirit-of-kiro/git/trees/main?recursive=1
44. GitHub: spirit-of-kiro LICENSE. https://raw.githubusercontent.com/kirodotdev/spirit-of-kiro/main/LICENSE
45. GitHub: sample-kiro-cost-analyzer README. https://raw.githubusercontent.com/aws-samples/sample-kiro-cost-analyzer/main/README.md
46. Tree: sample-kiro-cost-analyzer. https://api.github.com/repos/aws-samples/sample-kiro-cost-analyzer/git/trees/main?recursive=1
47. GitHub: cost-analyzer ci-test-workflow requirements.md. https://raw.githubusercontent.com/aws-samples/sample-kiro-cost-analyzer/main/.kiro/specs/ci-test-workflow/requirements.md
48. GitHub: sample-kiro-cost-analyzer LICENSE. https://raw.githubusercontent.com/aws-samples/sample-kiro-cost-analyzer/main/LICENSE
49. Tree: powers. https://api.github.com/repos/kirodotdev/powers/git/trees/main?recursive=1
50. Kiro docs: Create powers. https://kiro.dev/docs/powers/create.md
51. Kiro docs: Hook examples. https://kiro.dev/docs/hooks/examples.md
52. GitHub: InteractionKit LICENSE. https://raw.githubusercontent.com/Harpita-P/Kiro-InteractionKit/main/LICENSE
53. GitHub: rumorNet LICENSE. https://raw.githubusercontent.com/madsift/rumornet/main/LICENSE
54. GitHub: type-to-death LICENSE. https://raw.githubusercontent.com/BlackWolf0x/type-to-death/main/LICENSE
55. Kiro: Pricing. https://kiro.dev/pricing/
56. Kiro docs: Billing. https://kiro.dev/docs/billing.md
57. Kiro: Pricing. https://kiro.dev/pricing/
58. Kiro docs: Powers. https://kiro.dev/docs/powers.md
59. Kiro docs: Models. https://kiro.dev/docs/models.md
60. Kiro: Pricing. https://kiro.dev/pricing/
61. Kiro docs: Models. https://kiro.dev/docs/models.md
62. Kiroween 2026 rules. https://kiroween.devpost.com/rules
63. Kiroween 2026 rules. https://kiroween.devpost.com/rules
64. Kiroween 2026 rules. https://kiroween.devpost.com/rules
65. Kiroween 2026 rules. https://kiroween.devpost.com/rules
66. Kiro docs: Billing. https://kiro.dev/docs/billing.md
67. Kiro docs: Billing. https://kiro.dev/docs/billing.md
68. Kiro docs: Billing. https://kiro.dev/docs/billing.md
69. Kiro: Pricing. https://kiro.dev/pricing/
70. Kiro: Pricing. https://kiro.dev/pricing/
71. Devpost: Seance. https://devpost.com/software/seance
72. Devpost: Type To Death. https://devpost.com/software/type-to-death
73. Devpost: UnitSet. https://devpost.com/software/unitset
74. Devpost: SpookBnB. https://devpost.com/software/spookbnb-when-dark-mode-gets-truly-dark
75. Tree: SpookBnB. https://api.github.com/repos/Abel1011/SpookBnB/git/trees/main?recursive=1
76. Devpost: SpookBnB. https://devpost.com/software/spookbnb-when-dark-mode-gets-truly-dark
77. Devpost: Faxi. https://devpost.com/software/faxi-16iecy
78. Devpost: Faxi. https://devpost.com/software/faxi-16iecy
79. Devpost: rumorNet. https://devpost.com/software/rumornet
80. Devpost: rumorNet. https://devpost.com/software/rumornet
81. Devpost: Impulse Kit. https://devpost.com/software/impulse-kit
82. Tree: go-no-go. https://api.github.com/repos/nightowl2626/go-no-go/git/trees/main?recursive=1
83. Devpost: Seance. https://devpost.com/software/seance
84. Devpost: Seance. https://devpost.com/software/seance
85. Devpost: Splat-n-Treat. https://devpost.com/software/splat-n-treat
86. Devpost: BlueKai. https://devpost.com/software/bluekai-bluesky-on-a-flip-phone
87. Tree: BlueKai. https://api.github.com/repos/kevinl95/BlueKai/git/trees/main?recursive=1
88. Devpost: Type To Death. https://devpost.com/software/type-to-death
89. Tree: type-to-death. https://api.github.com/repos/BlackWolf0x/type-to-death/git/trees/main?recursive=1
90. Devpost: Zombie Blaster. https://devpost.com/software/zombie-blaster
91. Devpost: Upload Drive-In. https://devpost.com/software/upload-drive-in
92. Devpost: Denarii. https://devpost.com/software/denarii
93. Tree: denarii-mvp. https://api.github.com/repos/OracleOfAggieland/denarii-mvp/git/trees/main?recursive=1
94. Devpost: CleanClik. https://devpost.com/software/trashypal
95. Tree: cleanclik. https://api.github.com/repos/manuu-r/cleanclik/git/trees/develop?recursive=1
96. Devpost: CleanClik. https://devpost.com/software/trashypal
97. Devpost: Healthcare Burnout Platform. https://devpost.com/software/healthcare-worker-burnout-prevention-wellness-platform
98. Tree: healthcare-burnout-platform. https://api.github.com/repos/amishra06/healthcare-burnout-platform/git/trees/main?recursive=1
99. Devpost: Mirae Legends. https://devpost.com/software/mirae
100. Tree: mirae. https://api.github.com/repos/RuntimeRenegade/mirae/git/trees/main?recursive=1
101. Devpost: NetCraft AI. https://devpost.com/software/netcraft-ai
102. Devpost: BlueandCosmos. https://devpost.com/software/astrointellect-ai-driven-space-missions
103. Devpost: BlueandCosmos. https://devpost.com/software/astrointellect-ai-driven-space-missions
104. Kiroween 2026 rules. https://kiroween.devpost.com/rules
105. Kiro docs: Billing. https://kiro.dev/docs/billing.md
106. Kiroween 2026 rules. https://kiroween.devpost.com/rules
107. Kiroween 2026 rules. https://kiroween.devpost.com/rules
108. YouTube: Denarii video. https://www.youtube.com/watch?v=hZZlu-Ml3dc
