# OpenRailsNSW — starter Android project

This starter is the first working slice of the OpenRailsNSW Android app.

- **App display name:** `OpenRailsNSW`
- **Android application ID / Kotlin namespace:** `com.opencityrail` (using `opencityrail` as the package identifier)


- OpenStreetMap as the base map (MapLibre Native)
- Sydney Trains GTFS-Realtime vehicle positions from Transport for NSW
- GTFS-Realtime Protocol Buffers decoding
- Vehicle position markers updated every 15 seconds
- Tap a train marker to view its published vehicle and trip identifiers
- No phone-location permission is required

## Important: start from an Android Studio project

This source pack intentionally does not replace the Gradle wrapper executable files. The easiest setup is:

1. Open Android Studio on Windows.
2. Choose **New Project** → **Empty Views Activity**.
3. Set the project name to `OpenRailsNSW`.
4. Set the package name to `com.opencityrail`.
5. Choose **Kotlin** and **Kotlin DSL**.
6. Finish creating the project and let Android Studio complete its first Gradle sync.
7. Close the project.
8. Copy the contents of this starter folder into the new project folder, allowing the `app` folder and the root `.gradle.kts` files to be replaced.
9. Keep the new project's `gradlew`, `gradlew.bat`, and `gradle/wrapper/gradle-wrapper.jar` files. The supplied `gradle-wrapper.properties` selects Gradle 8.13.
10. Reopen the project in Android Studio and allow Gradle sync to finish.

Use a recent Android Studio version with JDK 17 support and Android SDK Platform 36 installed. If Android Studio asks to install SDK 36 or build tools, accept the SDK installation.

## Add your Transport for NSW API key

1. In the project root, open the existing `local.properties` file. Android Studio created it for your computer.
2. Do **not** delete the existing `sdk.dir=...` line.
3. Add a new line at the bottom:

   ```properties
   TFNSW_API_KEY=PASTE_YOUR_TFNSW_KEY_HERE
   ```

4. Save the file and sync the project again.

The Gradle build reads the key from `local.properties` and generates `BuildConfig.TFNSW_API_KEY`. The key is not stored in the Kotlin source files. This is a local development convenience, not a secure production secret store: a key embedded in an installed APK can be extracted. A public release should put the TfNSW request behind a small backend service or another approved key-management design.

Never commit or share `local.properties`.

## Run the app

1. Connect an Android phone with USB debugging enabled, or start an Android emulator.
2. Select the device in Android Studio.
3. Press the green **Run** button.
4. The map should open around Strathfield, Sydney.
5. The top panel should change to `LIVE · N vehicles · updated HH:mm:ss` after the first successful feed request.
6. Train positions should refresh about every 15 seconds. Tap a marker to inspect the feed identifiers.

The first map view uses the standard OpenStreetMap raster tile service. Keep the visible `© OpenStreetMap contributors` credit in the app. The public OSM tile servers have a usage policy; do not bulk-download or prefetch tiles. For a widely distributed app, select a suitable tile provider or host your own tiles and follow its terms.

## If something fails

- **`TfNSW API key missing`**: check that `TFNSW_API_KEY=...` is in the project's root `local.properties` file.
- **HTTP 401/403**: check that the key is valid and has access to the Sydney Trains vehicle-position feed.
- **HTTP 429**: reduce request frequency and check the API's rate-limit policy.
- **Map is blank**: check the Android Studio Logcat for MapLibre tile or network errors.
- **No markers**: confirm the feed request succeeds and inspect the Logcat output.

## Main files

- `app/src/main/java/com/opencityrail/MainActivity.kt` — map UI, marker rendering and 15-second refresh loop.
- `app/src/main/java/com/opencityrail/TfnswFeedClient.kt` — HTTP request and protobuf decoding.
- `app/build.gradle.kts` — dependencies and local API-key configuration.
- `app/src/main/AndroidManifest.xml` — internet permission and app entry point.

## Next planned features

1. OpenRailwayMap transparent overlays with a layer selector.
2. Better train symbols and marker decluttering at low zoom levels.
3. Service details, destination and next stops using GTFS static data / trip updates.
4. Bus, ferry, light rail and Sydney Metro feeds.
5. Search, favourites and vehicle-type filters.
