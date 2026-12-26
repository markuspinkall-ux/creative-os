#!/bin/bash
# Läuft im Android-Emulator (CI): installieren, starten, Fotos machen.
set -x
mkdir -p fotos
A=de.gibeonos.remote/.MainActivity
foto() { adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS >/dev/null 2>&1; sleep 1; adb exec-out screencap -p > "fotos/$1.png"; }
# Wie ein normales Handy: Pixeldichte 420, Deutsch, kein „App reagiert nicht“-Fenster vom Start
adb shell wm density 420
adb root >/dev/null 2>&1 && sleep 3 && adb shell "setprop persist.sys.locale de-DE; setprop ctl.restart zygote" && sleep 25
adb wait-for-device; adb shell 'while [ "$(getprop sys.boot_completed)" != "1" ]; do sleep 1; done'
sleep 20
adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS || true
adb shell input keyevent KEYCODE_HOME; sleep 2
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
adb shell am start -n $A --es demo entsperren; sleep 3
foto remote-6-entsperren
adb shell am start -n $A --es demo kamera; sleep 3
foto remote-7-kamera
adb shell am start -n $A --es demo kamera-koppeln; sleep 3
foto remote-8-kamera-koppeln
adb logcat -d -t 300 | grep -iE "gibeonos|AndroidRuntime|FATAL" > fotos/log.txt || true
