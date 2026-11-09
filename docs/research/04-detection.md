# Detector and Researcher: from a phone video to a verified make and model

Sources fetched 2026-11-08; older ones are dated.

## TL;DR

- Pick frames in code, not with ffmpeg's scene filter: decode at about 4 fps, score by Laplacian variance [17], keep the sharpest frame in each of 8 time buckets, add up to 4 label crops, and stay at 20 image blocks or fewer [2].
- Add a real OCR pass. Vision LLMs match cloud OCR on printed text [21] but are weak on rotated and fine-grained text [6][19][20] and miss attributes across several images [24]. OCR gives text boxes to crop and a second reading of model numbers.
- On Amazon Bedrock, Claude has no built-in web search, no web fetch and no URL image sources [9]. The Researcher needs a search API it calls as a client tool, a guarded page fetcher, and code that downloads reference images and sends them as base64 [3].
- Look up identifiers in code before the agent starts reasoning. FCC IDs go to FCCID.io (100 free queries a month) [39]; UPC/EAN codes go to UPCitemdb (100 free a day) [41]. fcc.gov refused both curl and WebFetch on 2026-11-08 (observed).
- Phones and other devices with screens may carry their FCC ID only on the screen [37], so a dead phone often has no readable regulatory label. Treat a missing label as a normal path, not an error.
- Compute confidence from evidence. Don't trust the model's own number: LLMs state confidence too high [27]. The best VLM drops from 98% to 75% accuracy on real-world photos with quality problems [25].

## Findings

### 1. Frame extraction

- ffmpeg rotates phone video to match its metadata by default [16]. That matters because Claude ignores image metadata [8]: if frames are exported without the rotation, the label reaches Claude sideways.
- Sharpness: ffmpeg's `blurdetect` filter scores blur without changing frames [13]. The simpler method is the variance of the Laplacian (low variance means blurry) [17], but the threshold depends on the footage [18] (2015 source). Rank frames against others from the same video instead of using a fixed cutoff (inference).
- `thumbnail` keeps the "most representative" frame of each batch [14]. That gives coverage across the video, but not the sharpest frame.
- `select='gt(scene,T)'` with T between 0.3 and 0.5 is meant for detecting cuts [15]. A continuous handheld orbit rarely crosses it (inference), so use it only to catch the user flipping the device.
- Recipe (inference): `ffmpeg -i in.mov -vf "fps=4,scale='min(1920,iw)':-2" -q:v 2 f_%03d.jpg`, then in Python keep the highest-variance frame in each of 8 time buckets and drop near-duplicates by perceptual hash.

### 2. Claude image limits and cost

- Up to 600 images per API request (100 on 200k-context models) [1]. Above 20 image blocks, a stricter size limit applies; keep a request to 20 or fewer blocks, or every image under 3,000 px [2].
- Bedrock accepts base64 only, at most 5 MB per image, and caps the total request size lower [3].
- Cost is ⌈w/28⌉ × ⌈h/28⌉ visual tokens [4]. Claude 4.7 and later models take up to 2,576 px on the long edge and 4,784 tokens per image [5]. A 1280×720 frame is about 1,196 tokens and a 1600×1200 crop about 2,494, so 8 frames plus 4 crops is roughly 20k image tokens per Detector call (inference from [4]).
- Anthropic's guidance on text: keep it legible, and crop to it without losing all of the surrounding context [7].

### 3. Label reading: vision LLM vs OCR

- On printed media, Claude Sonnet 4.5, Gemini 2.5 Pro and Google Vision tie for the top score, close to Textract and Azure [21]. But that benchmark covers letters, posters and similar documents, not product labels [22].
- OCRBench v2: most multimodal models score below 50/100, and fine-grained perception is one of the named weaknesses [19]. CC-OCR names multi-orientation text and repetition hallucination [20]. Claude's own docs warn about rotated and very small images [6].
- IndustryBench-MIPU (2026) tests nameplates [23]. Models were precise (86–94%) but recalled at most 49.9% of attributes, and reading several images at once cost 15–34 points of recall [24]. So read each label crop separately and merge in code (inference).
- OCR options:
  - Amazon Rekognition DetectText: covered by AWS credits, but returns at most 100 words per image [28] and only text within ±90° of horizontal [29]. Run it on crops, not whole frames.
  - Textract: built for documents [30].
  - Google Cloud Vision Text Detection: 1,000 free units a month, then $1.50 per 1,000 [31].
  - PaddleOCR: self-hosted, and claims scene-text support including industrial components [34].
- Glare: no source found. Ask the user to tilt the device and hold the label still for 2 seconds; the highlight moves between frames, so pick the label frame with the fewest blown-out pixels (inference).

### 4. Identifiers and lookups

- **Model or part number** (label, molded plastic): search the manufacturer's site.
- **FCC ID** = grantee code + product code [35], product code at most 14 characters [36]. Devices with screens may show it only on screen [37] or print it only on the packaging [38]. Look up with FCCID.io `/validate` and `/lookup` (by brand, model, MPN or EAN) [40]: 100 free queries a month, paid from $29 [39]. FCC's own search blocked automated fetches when tested (observed). Grantee codes are said to be 3 or 5 characters (unverified: fcc.gov returned 403).
- **UPC/EAN** (usually on packaging, rarely the device; inference): UPCitemdb, 100 free requests a day [41]; Verified by GS1 for the brand owner [42].
- **CE, UKCA, WEEE marks**: no lookup key (inference). **ISED "IC:" number**: Canada's Radio Equipment List (unverified).
- The grantee is the company that certified the device, which can be an OEM rather than the retail brand (inference from [35]).
- Serial numbers, IMEIs and MAC addresses are on the same labels. Never send them to search APIs, and drop them from stored artifacts (inference).

### 5. Verification and search APIs

- Claude web search tool: $10 per 1,000 searches plus tokens [10], but not available on Bedrock [9][11]. Claude Platform on AWS has it, billed through AWS Marketplace [12].
- Brave Search API: $5 per 1,000 requests, with $5 free credit a month [48].
- Tavily: 1,000 free credits a month [49], then $0.008 per credit [50].
- Exa: $10 free credit a month [51]; search from $4 per 1,000 [52].
- SerpApi (Google and Google Lens): 250 free searches a month [46], $25 for 1,000 [47]. Lens accepts uploaded images [45]; its "Products" mode is discontinued [44].
- Google Cloud Vision Web Detection: finds web pages that use matching images [33]; 1,000 free units a month, then $3.50 per 1,000 [32].
- Bing Search APIs, which included Visual Search: retired August 11, 2025 [43].

To compare against reference photos, Claude needs those photos as base64 on Bedrock [3][9]. The worker downloads 2 to 4 reference images through the guarded fetcher and asks Claude to check the user's frames against them, feature by feature.

### 6. Accuracy evidence and failure modes

- No benchmark of exact electronics model identification from photos turned up. The nearest evidence is listed below (inference about the gap).
- Product photos taken by blind and low-vision users (CHI 2026): 98% accuracy on clean images, 75% when problems such as blur, misframing or rotation are present [25].
- Vision LLMs do better on classes they saw often in training [26]. Expect weak results on no-name chargers, case fans and white-label power banks (inference).
- Stated confidence runs high [27] (2023/2024 source).
- Failure modes (inference): a generic device with no label; rebrands that share an OEM FCC ID; worn or peeled labels; a device that only had an e-label [37]; look-alike characters (0/O, 8/B, 5/S); regional variants with one suffix different; two devices in the same shot.

## Implications for e-waste

### Recommended Detector + Researcher design

**Media worker.** Extract frames as in §1 and run OCR (Rekognition or PaddleOCR) on each kept frame. Cut label crops from the OCR text boxes with about 15% padding; for crops with little text, also try a 180° rotation. Send overview frames at 1280 px long edge and crops at full resolution up to 2,576 px, JPEG quality about 90, under 5 MB each, 20 blocks or fewer per request.

**Detector (Sonnet).** Input: frames and crops, each labelled ("frame 3, t=4.2s"), plus an OCR table (frame, box, text, confidence). Prompt rules: copy identifiers exactly as printed, with `?` for unreadable characters; never infer a model number from appearance alone; always give a category, even when the brand is unknown. Output: `DetectionResult` plus `identifiers[]` (`{type, value, frames, ocr_agrees}`), `label_found` and `refilm_hint`.

**Deterministic lookups (code).** Normalize identifiers, then call FCCID.io, UPCitemdb, or a manufacturer-site search for the model string, and attach the results to the Researcher's input.

**Researcher (Sonnet).** Tools: `search` (Brave or Tavily), `fetch_page`, `fetch_image` (base64, SSRF-guarded), and `reverse_image` (SerpApi Lens or Vision Web Detection, only when no identifier was found). For each candidate, find the official page and at least 2 reference images, then score four features: label layout, connectors or ports, logo position, shape. Limit: 6 searches and 4 fetches per candidate (inference).

**Confidence score (code, not the model):**

+0.5 when OCR and Claude agree on the model string (or OCR finds it in ≥2 frames); +0.3 when a lookup validates an identifier; +0.2 when ≥3 of 4 visual features match; −0.4 for a conflicting identifier. At ≥0.8 show one candidate to confirm; at 0.5–0.8 show the top 3; below 0.5 ask for a still photo of the label or a typed model number.

**Retry rule.** On a mismatch, run the Detector once more with the Researcher's hint and new inputs: the next-sharpest frame in each bucket and rotated crops. Rerunning with identical inputs only returns the replay fixture. After a second mismatch, go to `awaiting_product_confirm`.

**Cache.** Video hash → frames; crop hash → OCR result; normalized identifier (`fcc:…`, `model:…`) → `VerifiedProduct` with sources, 30 days; search query → results, 7 days; reference images in S3 by URL hash.

**Test set (10 devices):** (1) 3.5-inch HDD, the demo; (2) 2.5-inch HDD or SATA SSD, small text; (3) wireless mouse, FCC ID underneath; (4) Wi-Fi router, glossy label; (5) recent smartphone, e-label only [37]; (6) no-name USB charger, should end at category only; (7) PC case fan, rebrands; (8) game controller, molded text; (9) earbud case, tiny curved label; (10) power bank, lithium and white-label. Score top-1 and top-3 accuracy and the correct "can't tell" rate on 6 and 7; aim for top-3 ≥ 8/10 (inference).

### Keep / change / drop

- **Keep** `docs/architecture.md` › Job state machine: at most 2 retries, then the user confirms. Add a "photo of the label" option.
- **Change** `docs/architecture.md` › Agents › 1 · Detector, "OCR coming from the model": add a dedicated OCR pass and the `identifiers[]` field [20][24].
- **Change** `docs/architecture.md` › Components › Media worker, "8 to 12 sharp keyframes": use 8 overview frames plus up to 4 crops, 20 blocks or fewer [2], at the resolutions above.
- **Change** `docs/architecture.md` › Agents › 2 · Researcher, "web search, web fetch, image fetch": make them client-side tools. Claude's server-side tools and URL images don't exist on Bedrock [9]. This agrees with README › Hosting and deployment.
- **Change** `docs/architecture.md` › 1 · Detector `confidence`, and `docs/demo-project.md` › What each agent should produce ("0.9"): replace the model's own number with the evidence score [27].
- **Contradiction:** `docs/deployment.md` › How much a job costs puts detection on Haiku 5.5, while `docs/architecture.md` › Components says Sonnet for the Detector. Recommendation: Haiku for triage only, Sonnet for reading labels (inference).
- **Change** `docs/architecture.md` › 3 · Teardown, FCC ID lookup: fcc.gov blocked automated fetches when tested. Use the FCCID.io API [39] and cache the results.
- **Keep** `docs/demo-project.md` › Why this device: an HDD has a printed model number and no e-label, which suits the high-precision path.

## Risks and open questions

- Not verified: the grantee-code length (fcc.gov returned 403), Rekognition's per-image price (table renders client-side), and whether AWS credits cover Claude Platform on AWS's Marketplace billing [12].
- fcc.gov may block the cluster's egress IPs too; check from ROSA early.
- The accuracy figures come from groceries [25], industrial products [24] and documents [21], not consumer electronics. Run the 10-device test before quoting any accuracy figure.
- Search API terms may limit caching or storing results (unverified). Read the terms of the provider you pick.
- Labels show serial numbers and IMEIs, and some videos will show faces. Redact them before storing or sending frames to third parties (inference).

## Sources

1. Claude Docs, Vision. https://platform.claude.com/docs/en/build-with-claude/vision (accessed 2026-11-08)
2. Claude Docs, Vision. https://platform.claude.com/docs/en/build-with-claude/vision
3. Claude Docs, Vision. https://platform.claude.com/docs/en/build-with-claude/vision
4. Claude Docs, Vision. https://platform.claude.com/docs/en/build-with-claude/vision
5. Claude Docs, Vision. https://platform.claude.com/docs/en/build-with-claude/vision
6. Claude Docs, Vision. https://platform.claude.com/docs/en/build-with-claude/vision
7. Claude Docs, Vision. https://platform.claude.com/docs/en/build-with-claude/vision
8. Claude Docs, Vision (FAQ). https://platform.claude.com/docs/en/build-with-claude/vision
9. Claude Docs, Claude in Amazon Bedrock. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock
10. Claude Docs, Web search tool. https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool
11. Claude Docs, Web search tool. https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool
12. Claude Docs, Claude Platform on AWS. https://platform.claude.com/docs/en/build-with-claude/claude-platform-on-aws
13. FFmpeg Filters Documentation, blurdetect. https://ffmpeg.org/ffmpeg-filters.html
14. FFmpeg Filters Documentation, thumbnail. https://ffmpeg.org/ffmpeg-filters.html
15. FFmpeg Filters Documentation, select. https://ffmpeg.org/ffmpeg-filters.html
16. ffmpeg Documentation, -autorotate. https://ffmpeg.org/ffmpeg.html
17. PyImageSearch, Blur detection with OpenCV (2015-09-07). https://pyimagesearch.com/2015/09/07/blur-detection-with-opencv/
18. PyImageSearch, Blur detection with OpenCV (2015-09-07). https://pyimagesearch.com/2015/09/07/blur-detection-with-opencv/
19. Fu et al., OCRBench v2 (rev. 2025-06-05). https://arxiv.org/abs/2501.00321
20. Yang et al., CC-OCR. https://arxiv.org/abs/2412.02210
21. AIMultiple, OCR Benchmark (updated 2026-07-29). https://research.aimultiple.com/ocr-accuracy/
22. AIMultiple, OCR Benchmark (updated 2026-07-29). https://research.aimultiple.com/ocr-accuracy/
23. Qi et al., IndustryBench-MIPU (2026-06-16). https://arxiv.org/abs/2606.14383
24. Qi et al., IndustryBench-MIPU (2026-06-16). https://arxiv.org/abs/2606.14383
25. Garg et al., Image quality and product captioning, CHI 2026 (rev. 2026-03-31). https://arxiv.org/abs/2511.08917
26. Zhang et al., Why are VLMs bad at image classification? (NeurIPS 2024). https://arxiv.org/abs/2405.18415
27. Xiong et al., Can LLMs express their uncertainty? (2023/2024). https://arxiv.org/abs/2306.13063
28. AWS, Rekognition: Detecting text. https://docs.aws.amazon.com/rekognition/latest/dg/text-detection.html
29. AWS, Rekognition: Detecting text. https://docs.aws.amazon.com/rekognition/latest/dg/text-detection.html
30. AWS, Amazon Textract pricing. https://aws.amazon.com/textract/pricing/
31. Google Cloud, Vision API pricing. https://cloud.google.com/vision/pricing
32. Google Cloud, Vision API pricing. https://cloud.google.com/vision/pricing
33. Google Cloud, Detect Web entities and pages. https://cloud.google.com/vision/docs/detecting-web
34. PaddleOCR README. https://github.com/PaddlePaddle/PaddleOCR
35. eCFR, 47 CFR 2.926 FCC identifier. https://www.ecfr.gov/current/title-47/section-2.926
36. eCFR, 47 CFR 2.926 FCC identifier. https://www.ecfr.gov/current/title-47/section-2.926
37. eCFR, 47 CFR 2.935 Electronic labeling. https://www.ecfr.gov/current/title-47/section-2.935
38. eCFR, 47 CFR 2.935 Electronic labeling. https://www.ecfr.gov/current/title-47/section-2.935
39. FCCID.io API. https://api.fccid.io/
40. FCCID.io API. https://api.fccid.io/
41. UPCitemdb API plans. https://devs.upcitemdb.com/
42. GS1, Verified by GS1. https://www.gs1.org/services/verified-by-gs1
43. Microsoft Learn, Bing Search APIs retirement. https://learn.microsoft.com/en-us/lifecycle/announcements/bing-search-api-retirement
44. SerpApi, Google Lens API. https://serpapi.com/google-lens-api
45. SerpApi, Google Lens API. https://serpapi.com/google-lens-api
46. SerpApi, Pricing. https://serpapi.com/pricing
47. SerpApi, Pricing. https://serpapi.com/pricing
48. Brave, Search API. https://brave.com/search/api/
49. Tavily Docs, Credits & Pricing. https://docs.tavily.com/documentation/api-credits
50. Tavily Docs, Credits & Pricing. https://docs.tavily.com/documentation/api-credits
51. Exa, Pricing. https://exa.ai/pricing
52. Exa, Pricing. https://exa.ai/pricing
