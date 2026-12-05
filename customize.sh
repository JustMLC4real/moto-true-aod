#!/system/bin/sh
# Install-time checks. Refuses to install anywhere this was not verified.

[ "$BOOTMODE" = true ] || abort "! Install through the Magisk app."

DEVICE=$(getprop ro.product.device)
CARRIER=$(getprop ro.carrier)
MOTO_OVERLAY=/product/overlay/MotoFrameworkResOverlayTrueAodIndia.apk

[ "$DEVICE" = merc ] || abort "! Only for the Motorola Edge 70 Pro (merc). This device: $DEVICE"
[ -f "$MOTO_OVERLAY" ] || abort "! Motorola's true AOD overlay is missing from this firmware; refusing to install."
[ "$CARRIER" = retin ] && abort "! Indian firmware (retin) already has true AOD; nothing to do."

ui_print "- Device: $DEVICE, software channel: $CARRIER"
ui_print "- After reboot: true always-on display available and switched on"
ui_print "- Turn it on or off with the Action button in Magisk"
ui_print "- Disable or remove in Magisk and reboot to undo"

# service.sh switches AOD on at the first boot after installing
touch "$MODPATH/first_boot"

set_perm "$MODPATH/service.sh" 0 0 0755
set_perm "$MODPATH/action.sh" 0 0 0755
set_perm "$MODPATH/uninstall.sh" 0 0 0755
