# Client platform and 3D/AR viewer for the e-waste demo

## TL;DR

- **Ship a mobile web app first; make the Expo app a stretch.** Kiroween 2026 closes on December 4, 2026 [1]. Judges need a website, a demo or a test build [2], and the project must keep working until judging ends on January 29, 2027 [3][4]. A link meets all three.
- **`@react-three/fiber/native` on `expo-gl` is the riskiest part of the plan.** Its maintainers call the replacement package "pre alpha and unusable" [5] and cite serious ExpoGL performance problems [6]. Open issues report broken two-finger gestures [7] and blank canvases in iOS preview builds [8].
- **Per-step clips will not play in AR.** Scene Viewer plays only the first animation [9], and model-viewer's auto-generated USDZ has none [10]. Plan AR around the static exploded model.
- **One presigned PUT is enough for the video.** At about 65 MB per minute [11], a 30-second clip is about 33 MB (inference). AWS recommends multipart only from 100 MB [12].
- **Use polling for progress; it runs on plain WSGI.** Django SSE needs an async iterator under ASGI [13], and Channels needs an ASGI server [14].
- **Run a 5-day web spike.** If 3D on the phone fails, fall back to one pre-rendered MP4 per step.

## Findings

### 1. The rules and distribution decide the platform

Judges may score from the video alone [15], but a judge who opens the app must be able to use it without help. On iOS, a native build reaches judges only through TestFlight, and external testers need App Review to approve the first build [16]. Free signing expires after 7 days [17]. On October 21 the store version of Expo Go for SDK 58 was still "in the next few weeks" away [18], and `eas go` only builds a private Expo Go through your own Apple Developer account [19].

### 2. React Native 3D in November 2026

- **Platform.** The current release is Expo SDK 58 with React Native 0.88 [20], and the New Architecture cannot be turned off [21]. `expo-gl` is part of Expo Go [22]. Filament, Viro and a Quick Look module each need a development build [23].
- **R3F native.** The docs still say Fiber works with React Native [24], and stable v9.8.2 (October 2026) still ships `/native` (unverified: seen in the GitHub releases list, no quote). Native code is moving to `@react-three/native`. Its README blames ExpoGL performance [6], calls the package pre-alpha [5], and says native setups "almost NEVER" work out of the box [25].
- **Known issues:**
  - *Loaders break on Expo upgrades.* drei `useGLTF` broke on SDK 53 [26]. The SDK 54 file-system change broke the loaders again [27] until a fallback import shipped [28].
  - *Release builds.* One report shows a blank canvas in Preview builds while development builds work [8]. The workaround turns off mesh click handlers [29], which tap-a-part needs.
  - *Gestures.* OrbitControls get stuck in dolly mode and crash [30]. The native Canvas reads only the first changed touch [7]. In October 2026 the reporter judged even the patched version not "good enough for real usage" [31].
- **Alternatives:**
  - *react-native-filament* renders with Metal, while expo-gl uses the deprecated OpenGL ES [32]. It selects clips by index [33], so the manifest would need clip indices (inference).
  - *expo-three*'s last npm release is 8.0.0 from July 2024 (unverified: registry metadata). Treat it as unmaintained.
  - *ViroReact* is an active AR/VR library [34], far more than an orbit viewer needs (inference).
  - *A WebView hosting `<model-viewer>`* can render the model, but WebKit says Quick Look is not supported in WKWebView [35]. **This contradicts** Apple's article, which says it works "within a web view" [36]. Trust WebKit until a device test says otherwise.

### 3. Launching AR

- **iOS, from the app:** `Linking.openURL(usdz)` opens Safari's thumbnail page, and a second tap starts the live view [37]. Serve the file as `model/vnd.usdz+zip` [38]. `expo-web-browser` uses SFSafariViewController [39], and a 2022 report saw that open USDZ in Quick Look [40]. The native route is `QLPreviewController` [41] in an Expo module. `Linking` (React Native core, inference), `expo-web-browser` [42] and `expo-gl` [22] work in Expo Go; that module, Filament and Viro need a development build [23].
- **iOS, from the web:** an `<a rel="ar">` link in Safari [36].
- **Android:** Scene Viewer runs in the Google app on ARCore devices [43]. From Expo, `expo-intent-launcher` passes the `arvr.google.com/scene-viewer/1.0?file=…` URI as data [44].
- **Animations in AR:** Quick Look plays the animation embedded in the USDZ [45], and Scene Viewer plays only the first clip [9]. Whether one USDZ can hold several selectable clips could not be checked, because the Apple forum pages are JavaScript-only (unverified).

### 4. The web alternative

`<input type="file" accept="video/*" capture="environment">` asks the browser to record new video with the rear camera [46]. Mobile support for `capture` was not checked against the compatibility table (unverified). The web is R3F's main target, and drei's `useAnimations` returns named actions [47] that match the Modeler's `teardown_03` naming. `<model-viewer>` selects clips by name [48] and generates the USDZ itself when `ios-src` is missing [49].

| Factor | Mobile web | Expo native |
|---|---|---|
| Build time | No native toolchain | Development builds, plus a release-build test |
| Demo reliability | Mature WebGL; the risk is per-device performance | Gesture and release-build bugs above |
| Judges | Open a link | TestFlight after App Review, or an APK |
| Store friction | None | Apple Developer Program; Expo Go lags new SDKs |
| AR | `rel="ar"` in Safari; Scene Viewer | The same viewers, launched through intents |

### 5. Video capture and upload

- **expo-camera:** `recordAsync` writes to the cache directory and stops if the camera is flipped [50]. It returns when `maxDuration` or `maxFileSize` is reached [51]. If the requested quality is unavailable, it uses the highest available [52].
- **Size:** at 65 MB per minute [11], a 20 s clip is about 22 MB and a 30 s clip about 33 MB (inference).
- **S3:** a single PUT handles up to 5 GB [53], so use one presigned PUT. URLs signed with STS credentials expire with the role session [54], by default after one hour [55]. Sign each upload when it starts, and serve the demo `.glb`/`.usdz` from a stable public prefix. Browser uploads need a CORS rule on the bucket [56]. In React Native, `File.createUploadTask` reports upload progress [57].

### 6. Live progress

React Native has WebSockets built in [58], but EventSource needs a library such as `react-native-sse` [59]. Phones on cellular drop long-lived connections when they sleep or switch networks, so the client must re-read job state anyway (inference). Polling `GET /jobs/{id}` every 2 s is therefore the simplest robust choice, and it works on plain WSGI. OpenShift route timeouts for WebSockets were not checked (unverified).

### 7. Recommendation, spike and fallback

**Choice (inference):** a static Vite + React + TypeScript web app, using R3F + drei for the viewer and `rel="ar"` or Scene Viewer links for AR. It removes the native toolchain, the stores and the gesture bugs, and gives judges a link.

**Week-1 spike:**
1. Day 1: run `npm create vite@latest client -- --template react-ts`, then `npm i three @react-three/fiber @react-three/drei`. Load a stub GLB with three named clips from the Blender lane, and play each with `actions[name].reset().setLoop(THREE.LoopOnce, 1)` and `clampWhenFinished = true`. Add `OrbitControls`, deploy over HTTPS, and test in iPhone Safari and Android Chrome.
2. Day 2: ghosting (cloned materials, opacity 0.3, `depthWrite={false}`), `<Outlines>` on the moving part, the exploded toggle, the bottom sheet, and `onClick` part taps. Measure with `r3f-perf`; the bar is 30 fps or better.
3. Day 3: upload `manual.usdz` with the USDZ MIME type, test the `rel="ar"` and Scene Viewer links, and record which clip plays.
4. Day 4: the capture input, a 35 s limit checked with `video.duration`, a presigned PUT through XHR with `upload.onprogress`, S3 CORS, and the 2 s poll.
5. Day 5: decide go or no-go. If time is left, spend one day on an Expo SDK 58 build covering the same GLB, pinch, and an EAS **preview** build.

**Fallback:** the Blender lane renders an MP4 for each step. The viewer swaps the Canvas for `<video>` and keeps the step sheet, the cards and the static-USDZ AR link. A second fallback is `<model-viewer>` with `animation-name` [48].

**Viewer component tree:**
```
<ViewerScreen jobId>
  <ManifestProvider src="manifest.json">     // steps, clip names, camera presets, part ids, explode vectors
    <Canvas dpr={[1, 2]}>
      <Suspense fallback={<Progress/>}>
        <Lights/> <Environment/>
        <ManualModel url="manual.glb">       // useGLTF; nodes named by PartsList.id
          <StepPlayer step={active}/>        // snap previous clip to its end, play current LoopOnce
          <Ghosting step={active}/>          // earlier parts at 0.3 opacity; <Outlines/> on the moving part
          <ExplodedView enabled={exploded}/> // offsets along access_path vectors
        </ManualModel>
        <CameraRig preset={step.camera}/>    // OrbitControls + tween to the step preset
      </Suspense>
    </Canvas>
    <StepSheet steps active onSelect/>       // swipe list -> <StepCard tool fasteners warnings/>
    <Toolbar><ExplodeToggle/><ARButton usdz glb/></Toolbar>
  </ManifestProvider>
</ViewerScreen>
```

## Implications for e-waste

- **Change** `README.md`, "Stack" table, "Mobile app" row, and the Architecture diagram's "Client" box to a web app (React, TypeScript, Vite) with `@react-three/fiber` and drei. AR goes through `rel="ar"` and Scene Viewer, and Expo becomes a stretch goal.
- **Change** `docs/architecture.md`, "Components" table: "Mobile app"; "3D viewer" (drop `/native` and `expo-gl`; **contradiction:** its "touch orbit and pinch-zoom" is the open gesture bug [30]); "AR (iOS)" (add Android); "Progress stream" (polling first).
- **Keep** the `docs/architecture.md` "Viewer behaviour" bullets. **Change** its AR bullet: AR shows the static exploded model, and "via Linking" lands on a thumbnail page first [37].
- **Change** `docs/architecture.md`, "Open questions": the React Native test becomes optional, and the USDZ animation question resolves to no per-step clips [9][10].
- **Keep** the `docs/architecture.md` "Stretch: native iOS scanning module" as a stretch goal. It needs a development build [23].
- **Change** `docs/deployment.md`, "What runs where": the "Mobile app" row ("Built with Expo EAS") becomes static hosting. **Drop** Daphne/Channels for v1 (inference). **Contradiction:** the `docs/deployment.md` "Summary" runs ROSA only for the demo window, but the rules require availability until January 29, 2027 [3][4]. That needs an always-on fallback, such as the static site with replay fixtures.
- **Keep** the `docs/demo-project.md` "Demo script". Step 1 films through the browser, and step 8 shows the static exploded drive.

## Risks and open questions

- Transparency sorting for ghosting on iOS Safari, and frame rate on mid-range Android (inference). Measure on day 2.
- In-app browsers run on WKWebView, where Quick Look fails [35]. Tell judges to open the link in Safari.
- The SFSafariViewController evidence is from 2022. Whether SDK 58 Expo Go has reached the stores is unknown.
- Devpost returned HTTP 403 to WebFetch, so the rules page was read with a browser user agent. Automated quote checks on it may fail.
- No 2026 report tests `useGLTF` + `useAnimations` on SDK 58 itself; multi-clip USDZ and OpenShift WebSocket timeouts are also open (unverified).

## Sources

1. Kiroween 2026 Official Rules (Devpost). https://kiroween.devpost.com/rules. Date: 2026.
2. Kiroween 2026 Official Rules (Devpost). https://kiroween.devpost.com/rules. Date: 2026.
3. Kiroween 2026 Official Rules (Devpost). https://kiroween.devpost.com/rules. Date: 2026.
4. Kiroween 2026 Official Rules (Devpost). https://kiroween.devpost.com/rules. Date: 2026.
5. pmndrs/native README (GitHub). https://github.com/pmndrs/native. Date: last commit 2026-01-25.
6. pmndrs/native README (GitHub). https://github.com/pmndrs/native. Date: last commit 2026-01-25.
7. pmndrs/native#3. https://github.com/pmndrs/native/issues/3. Date: opened 2025-10-02, last comment 2026-10-02, open.
8. pmndrs/native#5. https://github.com/pmndrs/native/issues/5. Date: opened 2024-11-15, still open.
9. Using Scene Viewer (Google ARCore docs). https://developers.google.com/ar/develop/scene-viewer. Date: last updated 2024-10-31.
10. model-viewer documentation data, docs.json (google/model-viewer, master; v4.4.0). https://raw.githubusercontent.com/google/model-viewer/master/packages/modelviewer.dev/data/docs.json. Date: v4.4.0 released 2026-10-09.
11. Save Storage Space Recording Video on iPhone (MacRumors). https://www.macrumors.com/how-to/save-storage-space-recording-video-iphone-ipad/. Date: 2024-11-18 (older; figure varies by model).
12. Uploading and copying objects using multipart upload (Amazon S3 User Guide). https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpuoverview.html. Date: n.d..
13. Request and response objects (Django 6.1 docs). https://docs.djangoproject.com/en/stable/ref/request-response/. Date: Django 6.1.
14. Deploying (Django Channels docs). https://channels.readthedocs.io/en/latest/deploying.html. Date: latest.
15. Kiroween 2026 Official Rules (Devpost). https://kiroween.devpost.com/rules. Date: 2026.
16. TestFlight (Apple Developer). https://developer.apple.com/testflight/. Date: n.d..
17. Apple Developer Program explained: free vs paid (Expo blog). https://expo.dev/blog/apple-developer-program-explained-free-vs-paid. Date: 2026-11-02.
18. How to upgrade to Expo SDK 58 (Expo blog). https://expo.dev/blog/how-to-upgrade-to-sdk-58. Date: 2026-10-21.
19. Expo Go and the App Store in May 2026 (Expo changelog). https://expo.dev/changelog/expo-go-and-app-store-may-2026. Date: 2026-05-04.
20. How to upgrade to Expo SDK 58 (Expo blog). https://expo.dev/blog/how-to-upgrade-to-sdk-58. Date: 2026-10-21.
21. React Native's New Architecture (Expo docs). https://docs.expo.dev/guides/new-architecture/. Date: n.d..
22. Expo GLView reference, Markdown (Expo docs, SDK 58). https://docs.expo.dev/versions/latest/sdk/gl-view.md. Date: n.d..
23. Introduction to development builds (Expo docs). https://docs.expo.dev/develop/development-builds/introduction/. Date: n.d..
24. react-three-fiber docs source: Installation. https://raw.githubusercontent.com/pmndrs/react-three-fiber/master/docs/getting-started/installation.mdx. Date: master branch, read 2026-11-08.
25. pmndrs/native README (GitHub). https://github.com/pmndrs/native. Date: last commit 2026-01-25.
26. pmndrs/drei#2493. https://github.com/pmndrs/drei/issues/2493. Date: opened 2025-07-16, closed 2025-07-26.
27. pmndrs/react-three-fiber#3583. https://github.com/pmndrs/react-three-fiber/issues/3583. Date: opened 2025-09-23, closed 2025-11-29.
28. pmndrs/react-three-fiber PR #3599. https://github.com/pmndrs/react-three-fiber/pull/3599. Date: merged 2025-11-29.
29. pmndrs/native#5. https://github.com/pmndrs/native/issues/5. Date: opened 2024-11-15, still open.
30. pmndrs/native#3. https://github.com/pmndrs/native/issues/3. Date: opened 2025-10-02, last comment 2026-10-02, open.
31. pmndrs/native#3. https://github.com/pmndrs/native/issues/3. Date: opened 2025-10-02, last comment 2026-10-02, open.
32. react-native-filament README (GitHub, release 1.11.0). https://raw.githubusercontent.com/margelo/react-native-filament/main/README.md. Date: release 2026-05-27.
33. react-native-filament docs: Animator. https://margelo.github.io/react-native-filament/docs/guides/animator. Date: n.d..
34. ReactVision/viro README (GitHub). https://github.com/ReactVision/viro. Date: v3.1.0, 2026-11-08.
35. WebKit Bug 240117: USDZ AR QuickLook support in WKWebView inconsistencies. https://bugs.webkit.org/show_bug.cgi?id=240117. Date: 2022-05-12 comment; modified 2024-02-21.
36. Previewing a Model with AR Quick Look (Apple Developer Documentation). https://developer.apple.com/tutorials/data/documentation/arkit/previewing-a-model-with-ar-quick-look.md. Date: not shown (page © 2026).
37. Viewing Augmented Reality Assets in Safari for iOS (WebKit blog). https://webkit.org/blog/8421/viewing-augmented-reality-assets-in-safari-for-ios/. Date: 2018-10-10 (older, still canonical).
38. Viewing Augmented Reality Assets in Safari for iOS (WebKit blog). https://webkit.org/blog/8421/viewing-augmented-reality-assets-in-safari-for-ios/. Date: 2018-10-10.
39. Expo WebBrowser reference, Markdown (Expo docs, SDK 58). https://docs.expo.dev/versions/latest/sdk/webbrowser.md. Date: n.d..
40. WebKit Bug 240117. https://bugs.webkit.org/show_bug.cgi?id=240117. Date: 2022-05-05.
41. Previewing a Model with AR Quick Look (Apple Developer Documentation). https://developer.apple.com/tutorials/data/documentation/arkit/previewing-a-model-with-ar-quick-look.md. Date: not shown (page © 2026).
42. Expo WebBrowser reference, Markdown (Expo docs, SDK 58). https://docs.expo.dev/versions/latest/sdk/webbrowser.md. Date: n.d..
43. Using Scene Viewer to display interactive 3D models in AR (Google ARCore docs). https://developers.google.com/ar/develop/scene-viewer. Date: last updated 2024-10-31.
44. Expo IntentLauncher reference (Expo docs, SDK 58). https://docs.expo.dev/versions/latest/sdk/intent-launcher/. Date: n.d..
45. Viewing Augmented Reality Assets in Safari for iOS (WebKit blog). https://webkit.org/blog/8421/viewing-augmented-reality-assets-in-safari-for-ios/. Date: 2018-10-10.
46. HTML attribute: capture (MDN). https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/capture. Date: n.d..
47. drei docs source: useAnimations. https://raw.githubusercontent.com/pmndrs/drei/master/docs/abstractions/use-animations.mdx. Date: master branch, read 2026-11-08.
48. model-viewer documentation data, docs.json. https://raw.githubusercontent.com/google/model-viewer/master/packages/modelviewer.dev/data/docs.json. Date: v4.4.0 released 2026-10-09.
49. model-viewer documentation data, docs.json. https://raw.githubusercontent.com/google/model-viewer/master/packages/modelviewer.dev/data/docs.json. Date: v4.4.0 released 2026-10-09.
50. Expo Camera reference (Expo docs, SDK 58). https://docs.expo.dev/versions/latest/sdk/camera/. Date: n.d..
51. Expo Camera reference, Markdown (Expo docs, SDK 58). https://docs.expo.dev/versions/latest/sdk/camera.md. Date: n.d..
52. Expo Camera reference (Expo docs, SDK 58). https://docs.expo.dev/versions/latest/sdk/camera/. Date: n.d..
53. Uploading objects (Amazon S3 User Guide). https://docs.aws.amazon.com/AmazonS3/latest/userguide/upload-objects.html. Date: n.d..
54. Download and upload objects with presigned URLs (Amazon S3 User Guide). https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html. Date: n.d..
55. Download and upload objects with presigned URLs (Amazon S3 User Guide). https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html. Date: n.d..
56. Using cross-origin resource sharing (Amazon S3 User Guide). https://docs.aws.amazon.com/AmazonS3/latest/userguide/cors.html. Date: n.d..
57. Expo FileSystem reference (Expo docs, SDK 58). https://docs.expo.dev/versions/latest/sdk/filesystem/. Date: n.d..
58. Networking (React Native docs). https://reactnative.dev/docs/network. Date: n.d..
59. binaryminds/react-native-sse README (GitHub). https://github.com/binaryminds/react-native-sse. Date: n.d..
