# Spec input: researcher

Paste the section below into a new Kiro spec (requirements-first) named `researcher`. Background: `docs/research/04-detection.md` and `docs/research/09-agents-llm.md`.

---

Build the Researcher stage. It verifies the Detector's candidates against real product pages and images, and writes a `VerifiedProduct` (`schemas/verified_product.schema.json`).

**Tools.** Every tool runs in our code. Bedrock offers no server-side web search, web fetch or image URLs.

- `search(query)`: Brave Search or Tavily, chosen by config.
- `fetch_page(url)`: an SSRF-guarded fetch that returns readable text.
- `fetch_image(url)`: SSRF-guarded; returns base64 and stores a copy in S3 under the hash of the URL.
- `reverse_image(frame)`: used only when the Detector found no identifier.

Before the agent starts, deterministic lookups run in code: FCC IDs go to FCCID.io and UPC/EAN codes to UPCitemdb. Their results are attached to the agent's input.

In replay mode (`LLM_PROVIDER=replay`, or a job with its `replay` flag), every tool and lookup returns its recorded result and makes no network call, and the model request names each result by its tool call, not its content (the `llm-replay` spec input, requirements 4 and 12). So replay spends no search credit and does not break when a page changes.

**Requirements (EARS).**

1. FOR each candidate, THE Researcher SHALL find the official product page and at least 2 reference images. It SHALL then score four features, each as `match`, `mismatch` or `unclear`: label layout, connectors or ports, logo position, and shape.
2. THE Researcher SHALL use at most 6 searches and 4 page fetches per candidate.
3. WHEN the verdict is `mismatch` or `ambiguous`, THE Researcher SHALL write a `hint` for the Detector.
4. THE system SHALL compute `confidence` in code from `confidence_basis`:
   - +0.5 when OCR and the model agree on the model string;
   - +0.3 when a lookup validates an identifier;
   - +0.2 when at least 3 of the 4 visual features match;
   - −0.4 when an identifier conflicts.
5. THE UI SHALL act on the confidence:
   - at 0.8 or above, show one candidate to confirm;
   - from 0.5 to 0.8, show the top 3;
   - below 0.5, ask for a photo of the label or a typed model number.
6. WHEN the Detector has been rerun twice and the Researcher still returns a mismatch, THE job SHALL move to `awaiting_product_confirm` with the best candidates. That is at most 2 Detector retries, as in the `orchestrator` spec input's requirement 3.
7. THE fetch tools SHALL refuse private, loopback, link-local and cloud-metadata addresses, checking again after DNS resolution.
8. THE system SHALL cache:
   - normalized identifier → VerifiedProduct, for 30 days;
   - search query → results, for 7 days.

**Properties for PBT.**

- Confidence always lies in [0, 1] for any combination of basis items.
- The SSRF guard rejects every address in 10/8, 172.16/12, 192.168/16, 127/8, 169.254/16 and ::1.

**Out of scope.** Detection itself.
