# Android build scenario (prepared, not run)

Nothing in this file has been executed for the production build. The build starts only when the owner gives an explicit go.
Written 12 Dec 2026.

## What the APK is
A Capacitor shell (`org.muwahid.mitaungkot`, minSdk 26, targetSdk 37) around the same React app as the website,
with `VITE_API_BASE=https://mitaungkot.muwahid.org` so every call goes to the production API.
Offline use relies on the saved package (plan, data layers, base map) and the JavaScript engine in the app, not on a server.

## Preconditions (all must be true before building)
1. The website is final, deployed, and `python deploy/build_info.py verify` prints MATCH.
2. API tests, ruff, web `tsc` and `vitest` pass; the online smoke test passes.
3. Release signing key decided (see below).
4. `versionCode` / `versionName` in `mobile/android/app/build.gradle` raised (now 1 / "1.0").
5. The owner has said "build" in chat.

## Steps
1. `cd web && set VITE_API_BASE=https://mitaungkot.muwahid.org && npm run build -- --outDir dist-android` (web bundle for the shell).
2. `cd mobile && npx cap sync android` (copies the bundle into the Android project).
3. Build in the Linux container, as in `mobile/build-apk.sh` (Gradle cannot open loopback sockets on the host):
   `docker run --rm -v "%CD%/mobile:/work" -v mita-gradle:/root/.gradle -v mita-androidsdk:/sdk eclipse-temurin:21-jdk sh /work/build-apk.sh`
   For production change `assembleDebug` to `assembleRelease` and sign (below).
4. Verify: `apksigner verify --print-certs`, install on a test phone and a tablet, run the checklist below.
5. Publish: replace the asset `mita-ungkot-debug.apk` (rename to `mita-ungkot.apk`) in GitHub Release `v1.0.0-hackathon`
   with its SHA-256 in the release notes; update `APK_URL` in `web/src/pages/Download.tsx` if the name changes; redeploy web.

## Signing
The current file is a debug-signed APK, fine for sideloading but not for Play Store or updates over a different key.
A release keystore is a secret: it is created by the owner (or with the owner's consent), kept outside the repository and
outside the public archive, and its password never goes into chat or git. Losing it means users cannot update in place.

## Optional on-device wording model (phase 2, separate decision)
- Not inside the APK. The app downloads a model file once on Wi-Fi to app storage, checks SHA-256, and uses it offline.
- A small `model-manifest.json` (name, version, URL, size, SHA-256, licence) is served by the API so the model can change without a new APK.
- Host the file on Hugging Face (public model repo) or a GitHub Release (limit 2 GB per file); not on BoxLite.
- Output must pass the same checks as the server (they need a JavaScript port); on any failure the app uses the template wording.
- Needs: licence read for the chosen model, a mid-range Android test phone, battery and speed measurements.
- Plugin: MediaPipe LLM Inference or llama.cpp through a Capacitor plugin. Not implemented yet.

## Test checklist on the device
Install, first run, language switch, plan a trip online, save and build the offline package, airplane mode, navigate with GPS,
log a catch, return online, sync, history shows the trip, background and resume, rotate on tablet, uninstall and reinstall.
Record device model, Android version and result for each line.

## Known limits
- iOS is not covered (PWA only).
- The embedded map has no tile layer; the base map is the shipped coastline.
- The package is only as fresh as its data layers; the app warns when a layer has passed its limit.
