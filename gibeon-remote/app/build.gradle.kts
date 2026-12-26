plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "de.gibeonos.remote"
    compileSdk = 35

    defaultConfig {
        applicationId = "de.gibeonos.remote"
        minSdk = 26
        targetSdk = 34
        versionCode = (System.getenv("GIBEON_REMOTE_VERSION_CODE") ?: "1").toInt()
        versionName = System.getenv("GIBEON_REMOTE_VERSION_NAME") ?: "1.0"
    }

    signingConfigs {
        create("gibeon") {
            // Fester Schlüssel, damit sich neue Fassungen über die alte installieren lassen
            storeFile = file("gibeon-remote.keystore")
            storePassword = "gibeonremote"
            keyAlias = "gibeonremote"
            keyPassword = "gibeonremote"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("gibeon")
        }
        debug {
            signingConfig = signingConfigs.getByName("gibeon")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-ktx:1.9.3")
    // QR-Codes scannen (Kamera)
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
    implementation("com.google.zxing:core:3.5.3")
    // Gesichtserkennung / Fingerabdruck des Handys vor dem Entsperren
    implementation("androidx.biometric:biometric:1.1.0")
    // Kamera für Studio: WebSocket mit festgelegtem Zertifikat
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("androidx.fragment:fragment-ktx:1.8.5")
}
