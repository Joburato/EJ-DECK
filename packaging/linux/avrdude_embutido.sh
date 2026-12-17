#!/bin/sh
# Copia o avrdude do sistema (com o avrdude.conf e as bibliotecas que não vêm em todo Linux) para
# packaging/avrdude/, que o ejdeck.spec põe dentro do app. O rpath $ORIGIN/lib faz ele achar as libs ali.
set -e
DEST="$(dirname "$0")/../avrdude"
rm -rf "$DEST" && mkdir -p "$DEST/lib"
cp "$(command -v avrdude)" "$DEST/avrdude"
cp "$(avrdude -v 2>&1 | sed -n 's/.*System wide configuration file is "\(.*\)".*/\1/p' | head -1 || true)" "$DEST/avrdude.conf" 2>/dev/null \
  || cp /etc/avrdude.conf "$DEST/avrdude.conf"
# glibc e o carregador ficam de fora: são do sistema de quem roda
ldd "$DEST/avrdude" | awk '/=> \// {print $3}' | grep -vE '/(libc|libm|libdl|libpthread|librt|ld-linux)[.-]' \
  | while read -r lib; do cp -L "$lib" "$DEST/lib/"; done
patchelf --set-rpath '$ORIGIN/lib' "$DEST/avrdude"
"$DEST/avrdude" -? 2>&1 | head -1
