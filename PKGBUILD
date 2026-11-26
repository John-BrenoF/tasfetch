# Maintainer: John-BrenoF <johnbrenosfcodex@gmail.com>
pkgname=tasfetch
pkgver=1.0.0
pkgrel=1
pkgdesc="System fetch inspirado no Neofetch, escrito em Python modular"
arch=('any')
license=('MIT')
depends=('python3')
source=()
sha256sums=()

package() {
  cd "$startdir"

  install -Dm755 tasfetch "$pkgdir/usr/lib/tasfetch/tasfetch.py"

  install -Dm644 modules/__init__.py "$pkgdir/usr/lib/tasfetch/modules/__init__.py"
  install -Dm644 modules/display.py   "$pkgdir/usr/lib/tasfetch/modules/display.py"
  install -Dm644 modules/hardware.py  "$pkgdir/usr/lib/tasfetch/modules/hardware.py"
  install -Dm644 modules/os_info.py   "$pkgdir/usr/lib/tasfetch/modules/os_info.py"

  install -Dm644 ascii/default.txt "$pkgdir/usr/share/tasfetch/ascii/default.txt"

  mkdir -p "$pkgdir/usr/bin"
  printf '%s\n' '#!/usr/bin/env bash' 'exec python3 /usr/lib/tasfetch/tasfetch.py "$@"' \
    > "$pkgdir/usr/bin/tasfech"
  chmod 755 "$pkgdir/usr/bin/tasfech"
}