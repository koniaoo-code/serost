plugins {
    id("com.android.application")
}

val keystorePath = System.getenv("SEROST_KEYSTORE")

android {
    namespace = "com.koniaoo.serost"
    compileSdk { version = release(36) }
    buildToolsVersion = "36.0.0"

    defaultConfig {
        applicationId = "com.koniaoo.serost"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.2.0"
    }

    signingConfigs {
        create("release") {
            if (!keystorePath.isNullOrBlank()) {
                storeFile = file(keystorePath)
                storePassword = System.getenv("SEROST_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("SEROST_KEY_ALIAS") ?: "serost"
                keyPassword = System.getenv("SEROST_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            if (!keystorePath.isNullOrBlank()) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
