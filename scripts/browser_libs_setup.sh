#!/usr/bin/env bash
# Make Playwright's bundled Chromium runnable without root.
#
# The sandbox has no root, so the shared libraries Chromium links against are
# fetched as .deb archives from deb.debian.org, extracted into
# $ATLAS_INFRA/browserlibs, and injected through LD_LIBRARY_PATH.
#
#   bash scripts/browser_libs_setup.sh
set -uo pipefail

INFRA="${ATLAS_INFRA:-$HOME/atlas-infra}"
PREFIX="$INFRA/browserlibs"
MIRROR="${DEBIAN_MIRROR:-http://deb.debian.org/debian/pool/main}"
mkdir -p "$PREFIX" "$INFRA/debs" "$INFRA/logs"

# package -> pool path (Debian bookworm amd64 runtime closure for Chromium)
DEBS=(
  "nss/libnss3_3.87.1-1+deb12u2_amd64.deb"
  "n/nspr/libnspr4_4.35-1_amd64.deb"
  "a/atk1.0/libatk1.0-0_2.46.0-5_amd64.deb"
  "a/at-spi2-core/libatspi2.0-0_2.46.0-5_amd64.deb"
  "a/at-spi2-core/libatspi-data_2.46.0-5_all.deb"
  "a/at-spi2-core/at-spi2-core_2.46.0-5_amd64.deb"
  "a/at-spi2-core/libatk-bridge2.0-0_2.46.0-5_amd64.deb"
  "m/mesa/libgbm1_22.3.6-1+deb12u1_amd64.deb"
  "m/mesa/libglapi0_22.3.6-1+deb12u1_amd64.deb"
  "l/libxkbcommon/libxkbcommon0_1.5.0-1_amd64.deb"
  "x/xcomposite/libxcomposite1_0.4.5-1_amd64.deb"
  "x/xdamage/libxdamage1_0.1.6-1_amd64.deb"
  "x/xrandr/libxrandr2_1.5.2-2+b1_amd64.deb"
  "x/xfixes/libxfixes3_6.0.0-2_amd64.deb"
  "x/libxi/libxi6_1.8-1+b1_amd64.deb"
  "x/libxtst/libxtst6_1.2.3-1.1_amd64.deb"
  "a/alsa-lib/libasound2_1.2.8-1+b1_amd64.deb"
  "c/cups/libcups2_2.4.2-3+deb12u9_amd64.deb"
  "libd/libdrm/libdrm2_2.4.114-1+b1_amd64.deb"
  "p/pango1.0/libpango-1.0-0_1.50.12+ds-1_amd64.deb"
  "p/pango1.0/libpangocairo-1.0-0_1.50.12+ds-1_amd64.deb"
  "c/cairo/libcairo2_1.16.0-7_amd64.deb"
  "e/expat/libexpat1_2.5.0-1+deb12u2_amd64.deb"
  "d/dbus/libdbus-1-3_1.14.10-1~deb12u1_amd64.deb"
  "f/fontconfig/libfontconfig1_2.14.1-4_amd64.deb"
  "f/freetype/libfreetype6_2.12.1+dfsg-5+deb12u4_amd64.deb"
  "h/harfbuzz/libharfbuzz0b_6.0.0+dfsg-3_amd64.deb"
  "f/fribidi/libfribidi0_1.0.8-2.1_amd64.deb"
  "libt/libthai/libthai0_0.1.29-1_amd64.deb"
  "libd/libdatrie/libdatrie1_0.2.13-2+b1_amd64.deb"
  "g/graphite2/libgraphite2-3_1.3.14-1_amd64.deb"
  "p/pixman/libpixman-1-0_0.42.2-1_amd64.deb"
  "libp/libpng1.6/libpng16-16_1.6.39-2_amd64.deb"
  "x/xcb/libxcb1_1.15-1_amd64.deb"
  "x/x11/libx11-6_1.8.4-2+deb12u2_amd64.deb"
  "x/x11/libx11-data_1.8.4-2+deb12u2_all.deb"
  "x/libxext/libxext6_1.3.4-1+b1_amd64.deb"
  "libb/libbsd/libbsd0_0.11.7-2_amd64.deb"
  "libm/libmd/libmd0_1.0.4-2_amd64.deb"
  "b/brotli/libbrotli1_1.0.9-2+b6_amd64.deb"
  "libb/libb2/libb2-1_0.98.1-1.1_amd64.deb"
  "libg/libgcrypt20/libgcrypt20_1.10.1-3_amd64.deb"
  "libg/libgpg-error/libgpg-error0_1.46-1_amd64.deb"
  "l/lz4/liblz4-1_1.9.4-1_amd64.deb"
  "x/xz-utils/liblzma5_5.4.1-0.2_amd64.deb"
  "libz/libzstd/libzstd1_1.5.4+dfsg2-5_amd64.deb"
  "s/systemd/libudev1_252.33-1~deb12u1_amd64.deb"
  "w/wayland/libwayland-server0_1.21.0-1_amd64.deb"
  "w/wayland/libwayland-client0_1.21.0-1_amd64.deb"
  "x/xau/libxau6_1.0.9-1_amd64.deb"
  "x/xdmcp/libxdmcp6_1.1.4-2_amd64.deb"
  "libx/libxcb/libxcb-render0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-shm0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-glx0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-dri3-0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-present0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-sync1_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-xfixes0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-randr0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-shape0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-xkb1_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-icccm4_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-image0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-keysyms1_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-render-util0_1.15-1_amd64.deb"
  "libx/libxcb/libxcb-util1_0.4.0-1+b1_amd64.deb"
  "libx/libxkbcommon/libxkbcommon-x11-0_1.5.0-1_amd64.deb"
  "libx/libxkbcommon/libxkbcommon0_1.5.0-1_amd64.deb"
  "libx/libxkbcommon-x11/libxkbcommon-x11-0_1.5.0-1_amd64.deb"
  "libx/libxcb-util/libxcb-util1_0.4.0-1+b1_amd64.deb"
  "g/glib/libglib2.0-0_2.74.6-2+deb12u5_amd64.deb"
  "g/glib/libglib2.0-data_2.74.6-2+deb12u5_all_amd64.deb"
  "p/pcre2/libpcre2-8-0_10.42-1_amd64.deb"
  "libf/libffi/libffi8_3.4.4-1_amd64.deb"
  "u/util-linux/libuuid1_2.38.1-5+deb12u3_amd64.deb"
  "s/shadow/libsubid1_1%3a4.13+dfsg1-1+deb12u4_amd64.deb"
)

failed=()
for entry in "${DEBS[@]}"; do
  url="$MIRROR/$entry"
  file="$INFRA/debs/${entry##*/}"
  [[ -f "$file" ]] || curl -fsSL -o "$file" "$url" 2>/dev/null || { failed+=("$entry"); continue; }
  if [[ "$file" == *.deb ]]; then
    dpkg-deb -x "$file" "$PREFIX" 2>/dev/null || true
    rm -f "$file"
  fi
done

[[ ${#failed[@]} -gt 0 ]] && printf '[browserlibs] unavailable: %s\n' "${failed[*]}"

# Chromium links libraries from both /usr/lib and /lib, so both directories
# must be on LD_LIBRARY_PATH. With only the first one, libdbus-1.so.3 stays
# unresolved and the browser exits before it can open a page.
LIBDIRS=()
for dir in "$PREFIX/usr/lib/x86_64-linux-gnu" "$PREFIX/lib/x86_64-linux-gnu"; do
  [[ -d "$dir" ]] && LIBDIRS+=("$dir")
done
IFS=':' ; printf '%s\n' "${LIBDIRS[*]}" > "$INFRA/browserlibs.path"; unset IFS
echo "[browserlibs] LD_LIBRARY_PATH=$(cat "$INFRA/browserlibs.path")"
echo "[browserlibs] extracted $(ls "${LIBDIRS[0]}" 2>/dev/null | wc -l) libraries into ${LIBDIRS[0]}"

# Fonts are mandatory: with no fontconfig file and no fonts, Skia aborts the
# renderer (SkFontMgr_FontConfigInterface not implemented) and every page
# crashes as soon as it draws text.
FONT_ROOT="${ATLAS_FONTS:-$INFRA/fonts}"
FONT_DIR="$FONT_ROOT/usr/share/fonts"
if [[ ! -d "$FONT_DIR" ]]; then
  FONT_DEB=$(curl -fsSL "http://deb.debian.org/debian/pool/main/f/fonts-liberation2/" \
    | grep -o 'fonts-liberation2_[0-9][^"]*_all\.deb' | sort -uV | tail -1)
  if [[ -n "$FONT_DEB" ]]; then
    curl -fsSL -o "$INFRA/debs/$FONT_DEB" \
      "http://deb.debian.org/debian/pool/main/f/fonts-liberation2/$FONT_DEB" \
      && dpkg-deb -x "$INFRA/debs/$FONT_DEB" "$FONT_ROOT" \
      && rm -f "$INFRA/debs/$FONT_DEB"
  fi
fi
if [[ -d "$FONT_DIR" ]]; then
  mkdir -p "$INFRA/fontconfig/cache"
  cat > "$INFRA/fontconfig/fonts.conf" <<EOF
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <dir>$FONT_DIR</dir>
  <cachedir>$INFRA/fontconfig/cache</cachedir>
</fontconfig>
EOF
  echo "[browserlibs] fontconfig=$INFRA/fontconfig/fonts.conf"
else
  echo "[browserlibs] no fonts extracted; Chromium will crash when it draws text"
fi
