import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Read the Transport for NSW key from the project's local.properties file.
// That file is excluded from source control and must never be shared publicly.
val localProperties = Properties().apply {
    val localFile = rootProject.file("local.properties")
    if (localFile.exists()) {
        localFile.inputStream().use { load(it) }
    }
}
val tfnswApiKey = localProperties.getProperty("TFNSW_API_KEY", "")
    .replace("\\", "\\\\")
    .replace("\"", "\\\"")

android {
    namespace = "com.opencityrail"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.opencityrail"
        minSdk = 23
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"

        buildConfigField("String", "TFNSW_API_KEY", "\"$tfnswApiKey\"")
    }

    buildFeatures {
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("org.maplibre.gl:android-sdk:13.6.1")
    implementation("org.mobilitydata:gtfs-realtime-bindings:0.0.8")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
}
