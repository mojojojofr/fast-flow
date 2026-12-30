#!/usr/bin/env bash
# The same package lists are used by installation and the dry-run checks.
packages_for() {
    case "$1" in
        arch)
            packages=(curl ca-certificates tar gzip python python-gobject python-cairo
                gtk3 gtk4 libadwaita libgomp libpulse xorg-xwayland gnome-settings-daemon
                xdg-desktop-portal-gnome)
            ;;
        ubuntu)
            packages=(ca-certificates tar gzip python3 python3-gi python3-gi-cairo
                python3-cairo gir1.2-gtk-3.0 gir1.2-gtk-4.0 gir1.2-adw-1 libgomp1
                pulseaudio-utils xwayland gnome-settings-daemon xdg-desktop-portal-gnome)
            ;;
        fedora)
            packages=(ca-certificates tar gzip python3 python3-gobject python3-cairo
                gtk3 gtk4 libadwaita libgomp pulseaudio-utils xorg-x11-server-Xwayland
                gnome-settings-daemon xdg-desktop-portal-gnome)
            ;;
        *) echo "Supported distributions are Arch Linux, Ubuntu and Fedora." >&2; return 1 ;;
    esac
    if ! command -v curl >/dev/null && [[ $1 != arch ]]; then packages+=(curl); fi
}

install_packages() {
    packages_for "$1"
    case "$1" in
        arch)
            if ! pacman -T "${packages[@]}" >/dev/null; then
                sudo pacman -S --needed --noconfirm "${packages[@]}"
            fi ;;
        ubuntu)
            if ! dpkg-query -W -f='${db:Status-Status}\n' "${packages[@]}" 2>/dev/null | awk '$0 != "installed" {exit 1}'; then
                sudo apt-get update
                sudo apt-get install -y "${packages[@]}"
            fi ;;
        fedora)
            if ! rpm -q "${packages[@]}" >/dev/null; then
                sudo dnf install -y "${packages[@]}"
            fi ;;
    esac
}
