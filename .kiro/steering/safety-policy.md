---
inclusion: fileMatch
fileMatchPattern: ["backend/agents/safety/**", "backend/agents/ideator/**", "backend/agents/manual/**", "templates/categories/**", "web/src/**/safety*", "web/src/**/disposal*"]
---

# Safety policy

The safety gate runs this rule table first, deterministically. The rules match on the hazards the job's category template lists (each by its `hazard_class`), on part names, and on the PartsList's hazard kinds; a job with no template has only the last two. On one target, `damaged_lithium` replaces `lithium_cell`. A finding's `required_step` is the template hazard's own `required_step` when it gives one, and this table's row text otherwise. Then one short model pass may add findings for parts the rules missed. A model finding never lowers an outcome that a rule set. Sources for each row are in `docs/research/10-safety-impact.md` §7.

| Hazard class | Outcome | Required manual step |
|---|---|---|
| `crt` (CRT TV or monitor) | `block_job` | Do not open. Hand off to Oregon E-Cycles or a certified recycler. |
| `microwave` | `block_job` | Hand off the whole unit. |
| `refrigerant` (fridge, dehumidifier, A/C) | `block_job` | Appliance recycler only. |
| `ionization_smoke_detector` | `block_job` | Remove the battery. Household garbage or a community program. |
| `damaged_lithium` (swollen, punctured, leaking or hot) | `block_job` | Stop charging. Isolate it. Contact the manufacturer. Never a collection box. |
| `beryllium_oxide` (RF transistor, magnetron ceramic) | `block_part` | Leave it intact. Never cut or grind. |
| `mains_psu_internal` (opening a mains supply or inverter) | `block_part` | Reuse only as a sealed unit. |
| `lithium_cell` (intact cell or pack) | `warn_constrain` | Plastic tools. Tape and bag it, and take it to hazardous-waste collection. It never powers a build. |
| `flash_capacitor` | `warn_constrain` | Remove the battery. Do not touch the leads. No reuse. |
| `ccfl_mercury` (CCFL backlight) | `warn_constrain` | Leave the lamps in place. If one breaks: air out the room, no vacuum. |
| `toner` | `warn_constrain` | Do not open it. No household vacuum. |
| `button_cell` | `warn` | Remove and tape it. Keep it away from children. |
| `loose_magnets` (magnets as a build output) | `warn` | Keep away from children, and 15 cm (6 in) from medical implants. |
| `lead_solder` | `note` | Wash hands. No food at the bench. |
| `data_bearing_media` (HDD, SSD, phone) | `note` | Wipe the data before teardown, or warn that the data remains on the platters or chips. |
| `magnets_sharp_glass` | `note` | Show the warning on the steps that touch the part. |

## Outcomes

- **`block_job`:** the job ends with a DisposalHandoff card. It contains:
  1. Why the job stopped.
  2. What to do now.
  3. What not to do: trash, curbside bin or mail.
  4. Drop-off options for the user's ZIP code, as links to locators. Do not cache Earth911 data.
  5. The manufacturer contact, for damaged batteries.
- **`block_part`:** the part stays where it is. The Manual routes around it, and the Ideator treats it as forbidden.
- **`warn_constrain`:** the part is forbidden in builds. The Manual adds the required step.
- **`warn` / `note`:** the Manual shows the text on every step that touches the part.

## Ideator rejects

The Ideator never offers:

- a weapon,
- a build that produces high voltage,
- a build powered by a salvaged cell.

The validator records any such idea in `BuildIdeas.rejected` with the reason. App-store rules and user safety both require this.

## Wording

Instructions are for a first-time maker. Write each warning as one imperative sentence placed on the step where it applies. Every manual carries the disclaimer pattern from `docs/research/10-safety-impact.md` §4.
