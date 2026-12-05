#!/system/bin/sh
# Moto True AOD: runs once per boot, then exits. No background service.
#
# The overlay in system/product/overlay sets the framework flag
# config_dozeAlwaysOnDisplayAvailable to true, the same thing Motorola's
# India-only overlay does. This script only checks that the overlay loaded,
# switches AOD on after the first install and writes status.log.

MODDIR=${0%/*}
LOG=$MODDIR/status.log
PKG=com.justmlc.trueaod.overlay

exec > "$LOG" 2>&1
echo "Moto True AOD $(grep -m1 '^version=' "$MODDIR/module.prop" | cut -d= -f2) - $(date '+%Y-%m-%d %H:%M:%S')"

n=0
until [ "$(getprop sys.boot_completed)" = 1 ]; do
    if [ "$n" -ge 180 ]; then
        echo "NOT CHECKED: boot did not complete within 180 seconds."
        exit 1
    fi
    sleep 1
    n=$((n + 1))
done

# Respect disabling/removing the module while this script was waiting.
if [ -f "$MODDIR/disable" ] || [ -f "$MODDIR/remove" ]; then
    echo "Module disabled or marked for removal; nothing changed."
    exit 0
fi

if ! cmd overlay list android 2>/dev/null | grep -q "\[x\] $PKG"; then
    echo "NOT ACTIVE: Android did not load the overlay ($PKG)."
    echo "AOD stays as Motorola ships it."
    exit 1
fi

available=$(cmd overlay lookup android android:bool/config_dozeAlwaysOnDisplayAvailable 2>/dev/null)
if [ "$available" != true ]; then
    echo "NOT ACTIVE: overlay loaded but config_dozeAlwaysOnDisplayAvailable reads [$available]."
    exit 1
fi
echo "Overlay active: config_dozeAlwaysOnDisplayAvailable = true"

# The settings service can still refuse calls right after boot_completed,
# so retry until the value reads back (at most 60 seconds).
set_aod() {
    i=0
    while [ "$i" -lt 60 ]; do
        settings put secure doze_always_on "$1" >/dev/null 2>&1
        [ "$(settings get secure doze_always_on 2>/dev/null)" = "$1" ] && return 0
        sleep 1
        i=$((i + 1))
    done
    return 1
}

if [ -f "$MODDIR/first_boot" ]; then
    if set_aod 1; then
        rm -f "$MODDIR/first_boot"
        echo "First boot after installing: AOD switched on."
    else
        echo "Could not switch AOD on (settings service not ready); will retry next boot."
    fi
fi

if [ "$(settings get secure doze_always_on 2>/dev/null)" = 1 ]; then
    echo "AOD: on"
else
    echo "AOD: off (tap Action in Magisk to switch it on)"
fi
