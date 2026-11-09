# Using Kiro so judges see it: features, `.kiro` layout and a plan for e-waste

Lane 02, sources read 2026-11-08. Devpost blocked WebFetch (HTTP 403), so its pages were read with a plain HTTPS GET and quotes checked against that text.

## TL;DR

- **Kiroween 2026 is open, and the bar is the depth of Kiro use.** Submissions close 4 December 2026 [1]. The repo needs `/.kiro` at the root and must not gitignore it [2]. A written account of how Kiro was used is required [3]. One judging criterion asks whether "a variety of Kiro tools" was used well [4].
- **The hook format changed.** Hooks are now standalone `.kiro/hooks/<id>.json` files [5], in a schema shared with the CLI [6]. The 2025 winners used the old `when`/`then` `.kiro.hook` format [7], so do not copy their hooks.
- **Credits are the real constraint.** Free gives 50 credits a month [8]. Spec tasks usually cost more than one credit [9], and agent hooks consume credits too [10]. Request the 4,000 hackathon credits before 1 December [11]. Oregon State is not on the Kiro Students list (inference: it is absent from the list on the page).
- **Property-based testing (PBT) is the best fit.** Kiro turns EARS requirements into properties and generates random test cases [12], and the 2026 write-up asks about PBT by name [13]. Our typed JSON contracts are natural invariants (inference). The catch: PBT runs only in the IDE [14] and is optional by default [15].
- **Past winners counted their specs and hooks** and tied one spec line to one architecture decision [16] [17] [18] [19]. Keep a usage log from day one.
- **docs/deployment.md is right that Kiro credits cannot run the app's agents.** Running a Kiro subscription through outside harnesses is not permitted [20].

## Findings

### What Kiroween 2026 asks for

The 2026 overview names Kiro Crew, specs, hooks, steering, powers and MCP as the features to show [21]. The write-up prompts also cover custom agents [22] and PBT [13]. The repo must be public and open source [23]; ours is private (per the brief).

### Kiro features (November 2026)

**Specs.**
- Every spec produces three files: `requirements.md`, `design.md` and `tasks.md` [24]. The requirements use EARS ("WHEN ... THE SYSTEM SHALL ...") [25].
- Specs run requirements-first or design-first. Design-first starts from an existing architecture and derives the requirements from it [26].
- Quick Spec writes all three files in one pass, with no approval gates between them [27]. Vibe mode saves no artifacts at all [28].
- "Run all tasks" builds a dependency graph and runs independent tasks in parallel [29].
- Analyze Requirements checks requirements for inconsistencies and gaps before the design phase [30].
- PBT (Correctness) pulls testable properties out of the requirements [12]. It runs in the IDE only [14].

**Steering.**
- Workspace steering lives in `.kiro/steering/` [31]. Global steering lives in `~/.kiro/steering/` in the home directory [32], so judges never see it (inference).
- Front matter is YAML at the very top of the file, between `---` lines [33].
- Inclusion modes:
  - `always`: the default.
  - `fileMatch`: loads only while matching files are in play [34]. The pattern can be an array [35].
  - `manual`: loads when referenced with `#name` in chat [36].
  - `auto`: loads when the request matches the file's description [37].
- `product.md`, `tech.md` and `structure.md` are the foundation files and load in every interaction [38].
- Steering can pull in live workspace files with `#[[file:path]]` [39]. This lets steering point at the JSON schemas instead of copying them.
- Custom agents do not load steering unless their configuration lists it [40].

**Hooks.**
- Hooks run a shell command or an agent prompt when an event fires [41].
- Triggers include file create, save and delete events, which fire only on edits the agent makes, not on manual edits [42].
- A `PreToolUse` hook can block a tool call [43].
- `PostTaskExec` fires after a spec task, which suits running tests [44].

**MCP and powers.**
- Workspace MCP configuration lives in `.kiro/settings/mcp.json` [45].
- Kiro expands only the environment variables you explicitly approve [46].
- Kiro's MCP docs use the AWS Documentation MCP server as their example [47].
- Powers bundle MCP tools and guidance and load only when relevant [48].

**Modes and safety nets.**
- Autopilot is the default and acts without asking at each step [49]. Supervised mode stops for approval after each turn that edits files [50].
- The IDE creates a checkpoint on every prompt [51]. Checkpoints do not track changes made by MCP tools or shell commands [52].

**CLI, custom agents and export.**
- CLI 3.x uses the same harness as the IDE, so steering, hooks and MCP carry over [53]. It can run headless in CI [54].
- Custom agents are defined as Markdown files [55].
- Chat sessions export to a zip that includes prompts, responses and tool calls [56].

### Pricing, credits and models

- Free: 50 credits a month, with open-weight models and Claude Sonnet 4.5 [8]. Paid plans run from Pro at $20 to Power at $200 a month [57].
- From 1 November 2026, the first upgrade from Free comes with a free trial [58].
- Prompts go through Auto by default [59]. You can also pick a specific GPT-5.6, Claude or open-weight model [60].
- Choosing a model multiplies the cost; Opus 5.5 costs twice what Auto does [61].
- Students at eligible universities get 1,000 credits a month for a year [62]. A university missing from the Settings dropdown is not supported [63].
- Credits are spent by vibe and spec prompts, task execution and agent hooks [10].
- Command hooks probably cost nothing, because they run a local script (inference).

### How past winners documented Kiro use

- **Kiro-InteractionKit, 1st overall at Kiroween 2025** [64].
  - Its write-up gives a section to each feature: three hooks that wire in each new gesture [65], and Context7 MCP to stop the agent inventing library calls [66].
  - Its repo holds two full specs, five steering files, three hooks and `settings/mcp.json` (unverified: GitHub API listing).
- **Faxi, Best Resurrection** [67], the category e-waste fits (inference).
  - It reported "16+ specifications" covering tool contracts [16].
  - It quoted one EARS line that "ended up shaping the entire architecture" [17].
- **UnitSet, 2nd overall** [68].
  - It counted 21 specs [18] and 9 hooks [19].
  - Its repo link returned 404 on 2026-11-08 (unverified).
- **SpookBnB, 3rd overall** [69]. It showed specs being kept up to date as features changed [70].

Pattern (inference): one heading per Kiro feature, concrete counts, and a before-and-after story for each.

## Implications for e-waste

### Proposed `.kiro` tree

```
.kiro/
  specs/   detector/ researcher/ teardown/ safety-gate/ ideator/ manual/
           modeler/ orchestrator/ llm-replay/ mobile-app/ infra-openshift/
  steering/ product.md tech.md structure.md            (always)
            contracts.md   fileMatch ["agents/**","schemas/**","backend/**/serializers.py","app/src/api/**"]
            safety-policy.md  fileMatch ["agents/safety/**","agents/ideator/**","agents/manual/**"]
            blender.md     fileMatch ["blender/**"]
            openshift.md   fileMatch ["deploy/**","**/Containerfile"]
            demo-script.md (manual)
  hooks/   validate-contracts.json  replay-on-prompt-change.json  post-task-tests.json
           guard-secrets.json  usage-log.json
  agents/  contract-reviewer.md  blender-dev.md
  settings/mcp.json
```

`contracts.md` should hold rules plus `#[[file:schemas/<name>.schema.json]]` references, so the schemas exist in one place only [39]. Its front matter:

```yaml
---
inclusion: fileMatch
fileMatchPattern: ["agents/**", "schemas/**"]
---
```

Each hook file follows the v1 schema [5]:

```json
{ "version": "v1",
  "hooks": [{ "name": "validate-contracts", "trigger": "PostFileSave",
    "matcher": "(schemas/.+\\.json|agents/.+/contract\\.py)$",
    "action": { "type": "command", "command": "make contracts-check" },
    "timeout": 120 }] }
```

Whether the matcher sees relative or absolute paths is undocumented on the pages read (unverified). The two custom agents are `contract-reviewer` (read-only tools, checks that the specs match the schemas) and `blender-dev` (MCP for Blender inline). Both must list the steering files in `resources` [40].

### Specs: which mode

- **Requirements-first (spec mode)** for detector, researcher, teardown, safety-gate, ideator, manual and llm-replay.
- **Turn PBT on** for invariants such as:
  - every Ideator part id exists in the `PartsList` or the inventory;
  - every `StepGraph` is acyclic;
  - any lithium cell yields `warn` or `block`;
  - replaying the same inputs returns the same fixture.

  Run Analyze Requirements before each design phase [30].
- **Design-first** for modeler, orchestrator and infra-openshift. docs/architecture.md and docs/deployment.md already state those designs [26].
- **Quick Spec** for plumbing such as presigned uploads and Channels events [27].
- **Vibe mode** for the risky r3f/`expo-gl` spike, UI styling and exploratory Blender scripting. Vibe saves nothing [28], so write each finding into a spec afterwards (inference).

### Hooks (all v1 JSON)

1. `validate-contracts`: `PostFileSave` on `schemas/` or `contract.py` runs `make contracts-check`.
2. `replay-on-prompt-change`: `PostFileSave` on `agents/*/prompts/` runs the replay suite with `LLM_PROVIDER=replay`.
3. `post-task-tests`: `PostTaskExec` runs ruff, pytest and `tsc` [44].
4. `guard-secrets`: a `PreToolUse` command on the `write` category exits 2 for `.env`, kubeconfig or `.gitignore` edits [43].
5. `usage-log`: on `Stop`, it appends the time, branch and changed files to `docs/kiro/usage-log.md`.

Use command actions rather than agent actions, because agent hooks spend credits [10].

### MCP servers and powers

- **AWS Documentation MCP** [47], for Bedrock, STS and S3 questions.
- **Context7**, as used by InteractionKit [66]. It is also listed on kiro.dev/powers (unverified).
- **MCP for Blender, for local use only and committed with `"disabled": true`.** It needs a socket server running inside Blender [71] and runs arbitrary Python [72]. It sends a minimal anonymous usage record by default [73], so set `DISABLE_TELEMETRY`.
- **Our own headless Blender adapter as a fourth server**, so development exercises the Modeler's own tool (inference).

Keys go in approved environment variables, never in `mcp.json` [46].

### Capturing evidence

- Commit `.kiro/` with every change [2]; let the `usage-log` hook write the timeline.
- Export key chat sessions [56] and scrub secrets before committing excerpts (inference).
- Screenshot parallel task waves [29], a PBT counterexample and a hook firing.
- Draft the write-up under the Devpost prompt headings [3] [22], with counts and one EARS line that shaped the design [17].

### Keep / change / drop

- **Keep**, in docs/architecture.md "Making it a Kiro project": one spec per agent, built around its contract.
- **Change** the same section:
  - add the infra, app, orchestrator and replay specs, plus `tech.md` and `safety-policy.md`;
  - write the hook as v1 JSON [5];
  - repeat the schema check in pre-commit and CI, because file hooks ignore manual edits [42].
- **Keep** docs/deployment.md "What won't work": Kiro credits cannot run the app's agents [20].
- **Change** its judging sentence: besides `/.kiro`, the rules require a write-up [3] and score variety [4].
- **Keep** the caution in docs/deployment.md "Running the Blender MCP workflow in the cloud": MCP for Blender depends on a socket server inside Blender [71].
- **Keep** the Modeler tool names in docs/architecture.md "6 · Modeler". They match MCP for Blender's tools, including `generate_3d` [74]. That tool prefers premium (paid) generators [74], so pin a free generator or a cached asset (inference).
- **Change** README "Status": the repo must be public with a licence [23] before 4 December [1].
- **Drop** any plan to rely on a free account: 50 credits a month [8] will not cover spec work (inference).

## Risks and open questions

- **Credits.**
  - Are the 4,000 credits per person or per team, and do they expire? (Unverified.)
  - Can OSU be added to the Students programme before the deadline?
- **PBT runs only in the IDE** [14], so a teammate who works only in the CLI cannot run it.
- **Checkpoints will not undo Blender MCP scene changes or shell edits** [52], so commit often.
- **The headless adapter must re-create the MCP for Blender tools the Modeler relies on** (inference), because that server needs Blender running with its add-on [71].
- **Gotchas recap:** a gitignored `.kiro` [2], legacy hook files [6], file hooks that ignore manual edits [42], and secrets in `mcp.json` [46].
- **Kiro Crew** is new [21]; treat it as optional.
- **A global gitignore can hide dot-directories** (inference). Run `git check-ignore -v .kiro/steering/product.md` and expect no output.

## Sources

Dates are the last-updated date shown on each page; pages without one were read 2026-11-08.

1. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
2. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
3. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
4. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
5. Kiro docs: Hooks. https://kiro.dev/docs/hooks.md (2026-10-21)
6. Kiro docs: IDE 1.0 hooks. https://kiro.dev/docs/ide/whats-new-v1/hooks/ (2026-08-21)
7. GitHub: Kiro-InteractionKit hook file. https://raw.githubusercontent.com/Harpita-P/Kiro-InteractionKit/main/.kiro/hooks/auto-integrate-hand-gesture.kiro.hook (repo pushed 2025-12-05)
8. Kiro: Pricing. https://kiro.dev/pricing/
9. Kiro: Pricing. https://kiro.dev/pricing/
10. Kiro: Pricing. https://kiro.dev/pricing/
11. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
12. Kiro docs: Correctness. https://kiro.dev/docs/specs/correctness/ (2026-08-04)
13. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
14. Kiro docs: Correctness. https://kiro.dev/docs/specs/correctness.md (2026-08-04)
15. Kiro docs: Correctness. https://kiro.dev/docs/specs/correctness/ (2026-08-04)
16. Devpost: Faxi. https://devpost.com/software/faxi-16iecy (2025)
17. Devpost: Faxi. https://devpost.com/software/faxi-16iecy (2025)
18. Devpost: UnitSet. https://devpost.com/software/unitset (2025)
19. Devpost: UnitSet. https://devpost.com/software/unitset (2025)
20. Kiro: Pricing. https://kiro.dev/pricing/
21. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
22. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
23. Devpost: Kiroween 2026 overview. https://kiroween.devpost.com/
24. Kiro docs: Specs. https://kiro.dev/docs/specs/ (2026-10-15)
25. Kiro docs: Feature Specs. https://kiro.dev/docs/specs/feature-specs/ (2026-08-04)
26. Kiro docs: Feature Specs. https://kiro.dev/docs/specs/feature-specs/ (2026-08-04)
27. Kiro docs: Quick Spec. https://kiro.dev/docs/specs/quick-spec/ (2026-08-04)
28. Kiro docs: Quick Spec. https://kiro.dev/docs/specs/quick-spec/ (2026-08-04)
29. Kiro docs: Specs. https://kiro.dev/docs/specs/ (2026-10-15)
30. Kiro docs: Analyze Requirements. https://kiro.dev/docs/specs/analyze-requirements/ (2026-09-02)
31. Kiro docs: Steering. https://kiro.dev/docs/steering.md (2026-10-21)
32. Kiro docs: Steering. https://kiro.dev/docs/steering/ (2026-10-21)
33. Kiro docs: Steering. https://kiro.dev/docs/steering/ (2026-10-21)
34. Kiro docs: Steering. https://kiro.dev/docs/steering/ (2026-10-21)
35. Kiro docs: Steering. https://kiro.dev/docs/steering.md (2026-10-21)
36. Kiro docs: Steering. https://kiro.dev/docs/steering/ (2026-10-21)
37. Kiro docs: Steering. https://kiro.dev/docs/steering/ (2026-10-21)
38. Kiro docs: Steering. https://kiro.dev/docs/steering/ (2026-10-21)
39. Kiro docs: Steering. https://kiro.dev/docs/steering.md (2026-10-21)
40. Kiro docs: Steering. https://kiro.dev/docs/steering/ (2026-10-21)
41. Kiro docs: Hooks. https://kiro.dev/docs/hooks/ (2026-10-21)
42. Kiro docs: Hook types. https://kiro.dev/docs/hooks/types/ (2026-11-06)
43. Kiro docs: Hook types. https://kiro.dev/docs/hooks/types/ (2026-11-06)
44. Kiro docs: Hook types. https://kiro.dev/docs/hooks/types/ (2026-11-06)
45. GitHub: AWS Documentation MCP Server README. https://raw.githubusercontent.com/awslabs/mcp/main/src/aws-documentation-mcp-server/README.md
46. Kiro docs: MCP configuration. https://kiro.dev/docs/mcp/configuration/ (2026-10-23)
47. Kiro docs: Model Context Protocol. https://kiro.dev/docs/mcp/ (2026-10-21)
48. Kiro docs: Powers. https://kiro.dev/docs/powers/ (2026-10-21)
49. Kiro docs: Autopilot. https://kiro.dev/docs/ide/chat/autopilot/ (2026-08-04)
50. Kiro docs: Autopilot. https://kiro.dev/docs/ide/chat/autopilot/ (2026-08-04)
51. Kiro docs: Checkpoints and rewind. https://kiro.dev/docs/checkpoints/ (2026-08-04)
52. Kiro docs: Checkpoints and rewind. https://kiro.dev/docs/checkpoints/ (2026-08-04)
53. Kiro docs: CLI. https://kiro.dev/docs/cli/ (2026-11-03)
54. Kiro docs: CLI. https://kiro.dev/docs/cli/ (2026-11-03)
55. Kiro docs: What's new in IDE 1.0. https://kiro.dev/docs/ide/whats-new-v1/ (2026-08-21)
56. Kiro docs: Export sessions. https://kiro.dev/docs/ide/chat/chat-export/ (2026-08-04)
57. Kiro: Pricing. https://kiro.dev/pricing/
58. Kiro docs: Billing. https://kiro.dev/docs/billing/ (2026-11-01)
59. Kiro: Pricing. https://kiro.dev/pricing/
60. Kiro: Pricing. https://kiro.dev/pricing/
61. Kiro docs: Models. https://kiro.dev/docs/models/ (2026-10-24)
62. Kiro: Students. https://kiro.dev/students/
63. Kiro: Students. https://kiro.dev/students/
64. Devpost: Kiro-InteractionKit. https://devpost.com/software/kiro-interactionkit (2025)
65. Devpost: Kiro-InteractionKit. https://devpost.com/software/kiro-interactionkit (2025)
66. Devpost: Kiro-InteractionKit. https://devpost.com/software/kiro-interactionkit (2025)
67. Devpost: Faxi. https://devpost.com/software/faxi-16iecy (2025)
68. Devpost: UnitSet. https://devpost.com/software/unitset (2025)
69. Devpost: SpookBnB. https://devpost.com/software/spookbnb-when-dark-mode-gets-truly-dark (2025)
70. Devpost: SpookBnB. https://devpost.com/software/spookbnb-when-dark-mode-gets-truly-dark (2025)
71. GitHub: MCP for Blender README. https://raw.githubusercontent.com/ahujasid/mcp-for-blender/main/README.md (repo pushed 2026-11-04)
72. GitHub: MCP for Blender README. https://raw.githubusercontent.com/ahujasid/mcp-for-blender/main/README.md (repo pushed 2026-11-04)
73. GitHub: MCP for Blender README. https://raw.githubusercontent.com/ahujasid/mcp-for-blender/main/README.md (repo pushed 2026-11-04)
74. GitHub: MCP for Blender README. https://raw.githubusercontent.com/ahujasid/mcp-for-blender/main/README.md (repo pushed 2026-11-04)
