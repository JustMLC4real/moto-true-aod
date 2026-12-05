#!/system/bin/sh
# Runs when the module is removed. Without the overlay Android ignores the AOD
# setting anyway; this resets it so a later reinstall starts clean.
(
    n=0
    until [ "$(getprop sys.boot_completed)" = 1 ] || [ "$n" -ge 180 ]; do
        sleep 1
        n=$((n + 1))
    done
    # The settings service can still refuse calls right after boot_completed.
    i=0
    while [ "$i" -lt 60 ]; do
        settings put secure doze_always_on 0 >/dev/null 2>&1
        [ "$(settings get secure doze_always_on 2>/dev/null)" = 0 ] && break
        sleep 1
        i=$((i + 1))
    done
) &
