#!/system/bin/sh
# Magisk "Action" button: switches AOD on or off and shows the boot status.

MODDIR=${0%/*}

echo "== Moto True AOD =="
if [ "$(cmd overlay lookup android android:bool/config_dozeAlwaysOnDisplayAvailable 2>/dev/null)" != true ]; then
    echo "The overlay is not active, so AOD cannot be switched on."
    echo "Reboot after installing. Boot status:"
    echo
    cat "$MODDIR/status.log" 2>/dev/null || echo "No status log yet."
    exit 0
fi

if [ "$(settings get secure doze_always_on)" = 1 ]; then
    settings put secure doze_always_on 0
    echo "Always-on display: OFF"
else
    settings put secure doze_always_on 1
    echo "Always-on display: ON"
fi
echo "Press the power button to see it."
echo
echo "Boot status:"
cat "$MODDIR/status.log" 2>/dev/null || echo "No status log yet."
