# Kiroween 2026 submission

Sources: `docs/research/01-hackathon.md` (rules, read 2026-11-08) and `02-kiro.md`. Times are Pacific.

## Checklist

| By | Artifact | Owner | Done |
|---|---|---|---|
| Nov 10 | Devpost registration for both members, with student details (LinkedIn, student email, year, degree, school) | | ☐ |
| Nov 10 | Kiro credit request on the Devpost Resources tab, one per member | | ☐ |
| Nov 10 | iFixit API key (`api@ifixit.com`), and the question whether a prize-bearing hackathon entry counts as noncommercial use | | ☐ |
| Nov 10 | One Haiku call on Bedrock; check Billing → Credits 48 hours later for the Marketplace line | | ☐ |
| Nov 10 | Ask the hackathon manager whether a device brand label may appear in the video | | ☐ |
| Nov 11 | Optional: Devpost Build Session, 10:00 AM | | ☐ |
| Ongoing | `.kiro/` committed with every change; `docs/kiro/usage-log.md` growing | | ☐ |
| Nov 27 | Feature freeze. Judges' URL live on the VM with test instructions | | ☐ |
| Dec 1, 12:00 PM | Hard deadline: credit requests | | ☐ |
| Dec 2 | Video under 3:00 (target 2:30), public on YouTube, no third-party trademarks or music | | ☐ |
| Dec 2 | Blog post that mentions Kiroween 2026; social post starting with `#KiroweenHackathon26` | | ☐ |
| Dec 2 | Repo public, OSI license (MIT) visible in the About section, `/.kiro` not gitignored (`git check-ignore -v .kiro/steering/product.md` prints nothing) | | ☐ |
| Dec 3 | Devpost form: Resurrection category, Best Student Project, description, Kiro write-up, repo URL, app URL, video URL | | ☐ |
| Dec 4, 2:00 PM | Submission deadline; also the deadline to redeem credits | | ☐ |
| Dec 4 – Jan 29 | App stays up and free for judges; iFixit key in place before anonymous access ends Jan 1 | | ☐ |

## Video plan

`.kiro/steering/demo-script.md` holds the shot list. Film on the phone the app targets, in Safari, not inside an in-app browser (AR Quick Look fails in WKWebView). Record the Kiro IDE for 20 seconds: a spec's tasks running, the traceability hook firing, one PBT counterexample.

## Description skeleton (Devpost "About the project")

- **Inspiration:** a drawer of dead gadgets; 62 billion kg of e-waste a year and 22.3% documented as recycled (Global E-waste Monitor 2024).
- **What it does:** film it → identified and verified → sourced parts list and safety gate → builds from only its parts → animated teardown and build manual in 3D and AR.
- **How we built it:** Django + Celery agents on Claude, typed JSON contracts with property tests, a headless Blender worker, a React + three.js web viewer, UBI images on Podman and OpenShift.
- **Challenges:** no server-side web tools on Bedrock; iFixit terms; AR plays one timeline; EEVEE needs a GPU.
- **Accomplishments:** the closed-world validator rejecting ideas live; a real device taken apart on stage.
- **What we learned:** one honest story.
- **What's next:** more device templates; the Expo app; user photo scans for exact geometry.

## Blog post outline (bonus prize)

Title idea: "Teaching agents to take a hard drive apart". Sections: the problem, why identification is the easy part, grounding and the closed-world rule, how Kiro specs mapped to agent contracts, what PBT caught, what we would do differently. Mention Kiroween 2026 by name.
