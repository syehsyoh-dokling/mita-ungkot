#!/bin/sh
# Builds the debug APK inside a Linux container (useful when Gradle cannot open loopback sockets on the host).
#   docker run --rm -v "$PWD/mobile:/work" -v mita-gradle:/root/.gradle -v mita-androidsdk:/sdk \
#     -v mita-android:/root/.android eclipse-temurin:21-jdk sh /work/build-apk.sh
# The mita-android volume keeps the debug signing key, so every build can update the app already on a phone.
set -e
export ANDROID_HOME=/sdk
if [ ! -d "$ANDROID_HOME/build-tools/35.0.0" ]; then
  apt-get update -qq && apt-get install -y -qq unzip curl >/dev/null
  mkdir -p "$ANDROID_HOME/cmdline-tools"
  curl -sSL -o /tmp/tools.zip https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip
  unzip -q /tmp/tools.zip -d /tmp/tools
  mv /tmp/tools/cmdline-tools "$ANDROID_HOME/cmdline-tools/latest"
  yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --licenses >/dev/null || true
  "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" "platforms;android-35" "build-tools;35.0.0"
fi
cp -r /work /build
cd /build/android
rm -f local.properties
echo "sdk.dir=$ANDROID_HOME" > local.properties
chmod +x gradlew
./gradlew assembleDebug --no-daemon -q
mkdir -p /work/out
cp app/build/outputs/apk/debug/app-debug.apk /work/out/mita-ungkot-debug.apk
ls -l /work/out
