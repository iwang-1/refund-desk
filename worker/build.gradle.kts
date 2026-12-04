plugins {
    kotlin("jvm") version "2.0.21"
    id("com.gradleup.shadow") version "8.3.5"
    application
}
repositories { mavenCentral() }
dependencies {
    implementation(platform("software.amazon.awssdk:bom:2.29.20"))
    implementation("software.amazon.awssdk:sqs")
    implementation("software.amazon.awssdk:dynamodb")
    implementation("software.amazon.awssdk:sfn")
    implementation("software.amazon.awssdk:url-connection-client")
    implementation("org.slf4j:slf4j-nop:2.0.16")
    testImplementation(kotlin("test"))
}
kotlin { jvmToolchain(17) }
application { mainClass.set("refunddesk.MainKt") }
tasks.test { useJUnitPlatform() }
