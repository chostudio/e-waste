# Spec input: web-client

Paste the section below into a new Kiro spec (requirements-first) named `web-client`. Background: `docs/research/07-client.md` and `docs/research/11-reuse-viewer.md`. Start from `npm create vite@latest web -- --template react-ts`.

---

Build the mobile web client. It covers:

1. capture and upload;
2. job progress;
3. product confirmation;
4. the ideation chat;
5. the 3D manual viewer;
6. AR.

**Requirements (EARS).**

1. BEFORE recording, THE client SHALL show a consent screen. It says that frames go to a third-party AI, that the raw video is deleted after 24 hours, and that the user should film only the device: no faces, mail or screens.
2. THE client SHALL record or pick a video with `<input type="file" accept="video/*" capture="environment">`. It SHALL reject clips over 30 seconds, and upload with one presigned S3 PUT that shows progress.
3. WHILE a job runs, THE client SHALL poll the job status every 2 seconds and show each stage as a progress list. It SHALL stop polling at a human pause, on `blocked`, on `ready` or on `failed`, and start again after it posts to the job. ON `failed`, it SHALL show the stored error, with one-tap deletion and a button to record again.
4. AT `awaiting_product_confirm`, THE client SHALL show one candidate when confidence is at least 0.8, the top 3 below that, and a label photo or typed model number below 0.5. WHEN the chosen candidate's category-template match in the status is a tie or none, it SHALL ask the user to pick one of the offered templates by label, or "none of these", and send the answer with `/confirm`.
5. THE ideation chat SHALL show ideas grouped by tier, and show rejected ideas with their reason. WHEN the status carries a `confirm_photo` text, the chat SHALL show it beside the first round with three optional answers, sent to `/photo`: a photo, "report a problem" naming a part, and "wrong category". The chat SHALL NOT wait for any of them.
6. THE viewer SHALL load the static GLB and `manifest.json`, and map part ids to scene nodes.
7. WHEN the user taps step k, THE viewer SHALL:
   - snap every part to its pose after step k−1;
   - play step k's clip once, built at runtime and held on its last frame, with the track that its `anim.type` needs: a `VectorKeyframeTrack` on `.position` for `translate`, a `QuaternionKeyframeTrack` on `.quaternion` for `rotate`, a `NumberKeyframeTrack` on `.material.opacity` for `fade_in` and `fade_out`, and no track for `none`;
   - WHEN `anim.tool_anim` is not `none`, play it on the tool node that the step's `tool` maps to by the tool table in the `modeler` spec input, for the same duration: a spin about the tool's long axis for `screwdriver_spin`, a short rocking tilt for `spudger_pry`. With no mapped tool node, skip it;
   - set earlier parts to 30% opacity;
   - outline the moving part with drei `<Outlines>`;
   - move the camera with `CameraControls.setLookAt(..., true)`.
8. THE viewer SHALL offer an explode slider that offsets each part by its manifest explode vector times the slider value.
9. THE step list SHALL live in a bottom sheet with snap points that leaves the canvas usable. Use react-modal-sheet; vaul is unmaintained.
10. THE "View in AR" button SHALL show the static exploded model without `<model-viewer>`: on iOS a plain `<a rel="ar">` link to the manifest's `usdz_key`, and on Android a Scene Viewer intent that opens the manifest's `exploded_glb_key`. WHEN the needed key is null, THE client SHALL hide the button.
11. THE viewer SHALL show an attribution card with iFixit credit and source links, plus asset credits from the manifest.
12. WHEN a job is blocked, THE client SHALL show the DisposalHandoff card, with an optional ZIP field that posts to `/api/jobs/{id}/zip` and refreshes the drop-off options.
13. THE client SHALL offer one-tap job deletion.
14. THE start screen SHALL offer "Try the recorded demo", which calls `POST /api/jobs/demo` and needs no recording. In that job the client SHALL pre-fill each pause from the status endpoint's `recorded_inputs` (product confirmation, inventory, chat messages, choice), because the demo replays a recorded path.
15. AT `awaiting_product_confirm` and in the ideation chat, THE client SHALL offer an inventory form: the extras the user has or will buy (name, quantity, and an optional spec such as a clock shaft's thread), the tools they own, and constraints such as "no drill". It SHALL post the form to `/inventory` as a `UserInventory` (`schemas/user_inventory.schema.json`), with an `inv_` id for each extra. The form is optional: a user who skips it starts with an empty inventory (the `orchestrator` spec input, requirement 13). In the chat, the client SHALL post a changed inventory before it posts the next message to `/ideate`.

**Tests.**

- Unit tests for the clip builder (position, rotation and opacity at t=0 and t=end, one per `anim.type`) and the explode math.
- One Playwright smoke test against replay data: load the demo job and play teardown step 1.

**Performance.** 30 fps on a mid-range phone, using `frameloop="demand"` and drei `PerformanceMonitor`.

**Out of scope.** An Expo app, which is a stretch goal; WebSockets.
