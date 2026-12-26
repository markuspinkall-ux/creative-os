#!/bin/bash
# Läuft im Android-Emulator (CI): installieren, starten, Fotos machen.
set -x
mkdir -p fotos
A=de.gibeonos.remote/.MainActivity
foto() { adb exec-out screencap -p > "fotos/$1.png"; }
adb install -r GibeonRemote.apk
adb shell pm grant de.gibeonos.remote android.permission.CAMERA || true
adb shell am start -n $A
sleep 6
foto remote-1-koppeln-leer
adb shell am start -n $A --es demo aus; sleep 4
foto remote-2-aus
adb shell am start -n $A --es demo weckt; sleep 3
foto remote-3-weckt
adb shell am start -n $A --es demo an; sleep 3
foto remote-4-an
adb shell am start -n $A --es demo koppeln; sleep 3
foto remote-5-koppeln
adb logcat -d -t 300 | grep -iE "gibeonos|AndroidRuntime|FATAL" > fotos/log.txt || true
