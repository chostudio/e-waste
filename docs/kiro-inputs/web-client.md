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
3. WHILE a job runs, THE client SHALL poll the job status every 2 seconds and show each stage as a progress list. It SHALL stop polling at a human pause, on `blocked`, or on `ready`.
4. AT `awaiting_product_confirm`, THE client SHALL show one candidate when confidence is at least 0.8, the top 3 below that, and a label photo or typed model number below 0.5.
5. THE ideation chat SHALL show ideas grouped by tier, and show rejected ideas with their reason.
6. THE viewer SHALL load the static GLB and `manifest.json`, and map part ids to scene nodes.
7. WHEN the user taps step k, THE viewer SHALL:
   - snap every part to its pose after step k−1;
   - play step k's clip once, built at runtime as a `VectorKeyframeTrack`, held on its last frame;
   - set earlier parts to 30% opacity;
   - outline the moving part with drei `<Outlines>`;
   - move the camera with `CameraControls.setLookAt(..., true)`.
8. THE viewer SHALL offer an explode slider that offsets each part by its manifest explode vector times the slider value.
9. THE step list SHALL live in a bottom sheet with snap points that leaves the canvas usable. Use react-modal-sheet; vaul is unmaintained.
10. THE "View in AR" button SHALL use `rel="ar"` with the USDZ on iOS and a Scene Viewer intent on Android, showing the static exploded model.
11. THE viewer SHALL show an attribution card with iFixit credit and source links, plus asset credits from the manifest.
12. WHEN a job is blocked, THE client SHALL show the DisposalHandoff card.
13. THE client SHALL offer one-tap job deletion.

**Tests.**

- Unit tests for the clip builder (positions at t=0 and t=end) and the explode math.
- One Playwright smoke test against replay data: load the demo job and play teardown step 1.

**Performance.** 30 fps on a mid-range phone, using `frameloop="demand"` and drei `PerformanceMonitor`.

**Out of scope.** An Expo app, which is a stretch goal; WebSockets.
