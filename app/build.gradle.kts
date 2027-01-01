import com.android.compose.screenshot.tasks.PreviewScreenshotValidationTask
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

import java.time.Duration

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.detekt)
    alias(libs.plugins.screenshot)
}

android {
    experimentalProperties["android.experimental.enableScreenshotTest"] = true
    lint.warningsAsErrors = true
    testOptions.unitTests.isIncludeAndroidResources = true
    testOptions.unitTests.all { test ->
        // Only host unit tests. Screenshot and ordered device tasks have different lifetimes.
        test.timeout.set(Duration.ofMinutes(15))
        test.maxParallelForks = providers.gradleProperty("hostTestWorkers").orNull?.toInt()?.also {
            require(it in 1..4) { "hostTestWorkers must be between 1 and 4" }
        } ?: 1
        // Robolectric downloads its Android runtime outside Gradle's repositories.
        providers.gradleProperty("mavenCentralMirror").orNull?.let { mirror ->
            test.systemProperty("robolectric.dependency.repo.url", mirror)
        }
    }
    namespace = "me.haroldmartin.einkapp"
    // Compose 1.13.1's AARs require compileSdk 37.1 or later.
    compileSdk {
        version = release(37) {
            minorApiLevel = 1
        }
    }

    defaultConfig {
        applicationId = "me.haroldmartin.einkapp"
        manifestPlaceholders["launcherLabel"] = "@string/app_name"
        minSdk = 29
        targetSdk = 37
        versionCode = 1
        versionName = "0.1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    packaging.resources.excludes += setOf("native/**", "META-INF/versions/**/OSGI-INF/**")

    buildTypes {
        debug {
            val sandbox = providers.gradleProperty("isolatedDeviceTest").isPresent
            val copy = providers.gradleProperty("debugCopy").orNull
            if (copy != null) {
                require(!sandbox && copy.matches(Regex("[a-z][a-z0-9]{0,15}"))) {
                    "Use a short lowercase debugCopy name outside device tests"
                }
                manifestPlaceholders["launcherLabel"] = "$copy (debug)"
            }
            applicationIdSuffix = when {
                sandbox -> ".sandbox"
                copy != null -> ".debug.copy.$copy"
                else -> ".debug"
            }
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_21
        targetCompatibility = JavaVersion.VERSION_21
    }
    buildFeatures {
        compose = true
    }
}

kotlin {
    compilerOptions {
        jvmTarget = JvmTarget.JVM_21
    }
}

dependencies {
    implementation(libs.androidx.core)
    implementation(libs.androidx.lifecycle.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.datastore.preferences)
    implementation(libs.androidx.datastore.core.android)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.riso.compose)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.foundation)
    implementation(libs.androidx.material3)
    implementation(libs.androidx.ui)
    implementation(platform(libs.androidx.compose.bom))

    screenshotTestImplementation(libs.screenshot.validation)
    screenshotTestImplementation(libs.androidx.ui.tooling)
    screenshotTestImplementation(libs.androidx.ui.preview)

    testImplementation(platform(libs.androidx.compose.bom))
    testImplementation(libs.androidx.ui.test.junit4)
    debugImplementation(libs.androidx.ui.test.manifest)
    testImplementation(libs.androidx.junit)
    testImplementation(libs.robolectric)
    testImplementation(libs.junit)

    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.ui.test.junit4)
    androidTestImplementation(platform(libs.androidx.compose.bom))

    detektPlugins(rootProject.libs.detekt.ktlint.wrapper)
    detektPlugins(rootProject.libs.detekt.hbmartin)
    detektPlugins(rootProject.libs.detekt.compose)
}

detekt {
    config.setFrom(rootProject.files("config/detekt/detekt.yml"))
}

tasks.withType<dev.detekt.gradle.Detekt>().configureEach {
    jvmTarget = JavaVersion.VERSION_21.toString()
}

// PixelPerfect counts changed pixels. Allow 1–2 at the reviewed preview sizes.
tasks.withType<PreviewScreenshotValidationTask>().configureEach {
    testEngineInput.threshold = 0.0000006f
}
