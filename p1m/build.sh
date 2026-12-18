#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}
bt=${BUILD_TOOLS:-$sdk/build-tools/34.0.0}
jar=${ANDROID_JAR:-$sdk/platforms/android-34/android.jar}
out=build/p1m
mkdir -p "$out/classes"
python3 ui.py --p1m
compiler=(java -m jdk.compiler/com.sun.tools.javac.Main)
if [[ -n ${ECJ_JAR:-} ]]; then compiler=(java -jar "$ECJ_JAR" -proc:none); fi
"${compiler[@]}" -source 8 -target 8 -bootclasspath "$jar" \
    -d "$out/classes" p1m/Menu.java
"$bt/d8" --min-api 21 --lib "$jar" --output "$out" "$out"/classes/org/uoad/p1m/*.class
"$bt/aapt2" compile --dir "$out/res" -o "$out/resources.zip"
"$bt/aapt2" link -I "$jar" --manifest p1m/AndroidManifest.xml \
    -A "$out/assets" -o "$out/raw.apk" "$out/resources.zip"
zip -qj "$out/raw.apk" "$out/classes.dex"
"$bt/zipalign" -f 4 "$out/raw.apk" "$out/aligned.apk"
key="$HOME/.local/share/uoad/p1m-debug.jks"
if [[ ! -f $key ]]; then
    mkdir -p "$(dirname "$key")"
    (umask 077; keytool -genkeypair -keystore "$key" -storepass android -keypass android \
        -alias uoad -keyalg RSA -keysize 2048 -validity 3650 -dname "CN=UOAD Demo")
fi
"$bt/apksigner" sign --ks "$key" --ks-pass pass:android --v1-signing-enabled true \
    --out build/UOAD-P1m.apk "$out/aligned.apk"
"$bt/apksigner" verify --verbose --min-sdk-version 21 build/UOAD-P1m.apk
