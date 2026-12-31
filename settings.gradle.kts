pluginManagement {
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        providers.gradleProperty("mavenCentralMirror").orNull?.let { maven(it) }
        // Some plugins are only here. Gradle stops at a repository that answers HTTP 429, so ask Maven Central last.
        gradlePluginPortal()
        mavenCentral()
    }
}
plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        // A mirror can lack recent versions, so Maven Central stays as the fallback.
        providers.gradleProperty("mavenCentralMirror").orNull?.let { maven(it) }
        mavenCentral()
    }
}

rootProject.name = "eink-app-template"
include(":app")
