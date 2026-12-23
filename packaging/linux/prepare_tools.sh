#!/usr/bin/env bash
# Baut die mitgelieferten Hilfsprogramme für Linux aus den Quellen und legt sie in einen Werkzeug-Cache:
#   ffmpeg (nur Audio, LGPL), tesseract (OCR, elf Sprachen), sdocx-cli (Samsung Notes), uv, X11-Hilfsbibliotheken von Qt,
#   AppImage-Laufzeit sowie eine kleine Fassung von OpenCV als Python-Paket (wheels/)
#
# Aufruf:  packaging/linux/prepare_tools.sh <cache-ordner> [ffmpeg] [tesseract] [tessdata] [sdocx] [uv] [x11] [appimage] [opencv]
#
# Benötigt: C/C++-Compiler, make, cmake, nasm, pkg-config, cargo, git, curl, dpkg-deb, patchelf, uv.
# Die Programme laufen nur auf Systemen mit mindestens der glibc des Baurechners. Der veröffentlichte Stand ist mit den
# Compilern von conda-forge gegen glibc 2.28 gebaut (siehe docs/LINUX.md); CC, CXX, AR, RANLIB, STRIP werden beachtet.
set -euo pipefail

LAME_VERSION=3.100
LAME_SHA256=ddfe36cab873794038ae2c1210557ad34857a4b6bdc515785d1da9e175b1da1e
FFMPEG_VERSION=9.1
ZLIB_TAG=v1.3.1
LIBPNG_TAG=v1.6.59
LEPTONICA_TAG=1.87.0
TESSERACT_TAG=5.5.6
OPENCV_VERSION=4.14.0
SDOCX_TAG=sdocx-cli-v0.7.0
UV_VERSION=0.11.32
APPIMAGE_RUNTIME=20251108
APPIMAGE_SHA256=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d

[ $# -ge 1 ] || { sed -n '2,14p' "$0"; exit 1; }
mkdir -p "$1"
CACHE=$(cd "$1" && pwd)
shift
WHAT=("$@")
[ ${#WHAT[@]} -gt 0 ] || WHAT=(ffmpeg tesseract tessdata sdocx uv x11 appimage opencv)
SRC=$CACHE/src
PREFIX=$CACHE/static
mkdir -p "$SRC" "$PREFIX"
JOBS=$(nproc)
CC=${CC:-gcc}
CXX=${CXX:-g++}
STRIP=${STRIP:-strip}
export CC CXX
# keine Ordnernamen des Baurechners in die Programme schreiben
export CFLAGS="${CFLAGS:-} -ffile-prefix-map=$CACHE=." CXXFLAGS="${CXXFLAGS:-} -ffile-prefix-map=$CACHE=."

wants() { local w; for w in "${WHAT[@]}"; do [ "$w" = "$1" ] && return 0; done; return 1; }
fetch() { [ -s "$2" ] || { curl -fsSL --retry 3 -o "$2.part" "$1" && mv "$2.part" "$2"; }; }
clone() { [ -d "$3/.git" ] || git -c advice.detachedHead=false clone -q --depth 1 --branch "$2" "https://github.com/$1" "$3"; }
cmake_static() {
  local dir=$1; shift
  cmake -S "$SRC/$dir" -B "$SRC/$dir/build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_PREFIX_PATH="$PREFIX" \
    -DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF -DCMAKE_INSTALL_LIBDIR=lib -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 "$@" >/dev/null 2>&1
  cmake --build "$SRC/$dir/build" -j "$JOBS" >/dev/null
  cmake --install "$SRC/$dir/build" >/dev/null
}

if wants ffmpeg; then
  echo "== LAME $LAME_VERSION"
  fetch "https://downloads.sourceforge.net/project/lame/lame/$LAME_VERSION/lame-$LAME_VERSION.tar.gz" "$SRC/lame.tar.gz"
  echo "$LAME_SHA256  $SRC/lame.tar.gz" | sha256sum -c --quiet
  tar xzf "$SRC/lame.tar.gz" -C "$SRC"
  (cd "$SRC/lame-$LAME_VERSION" && ./configure --prefix="$PREFIX" --disable-shared --enable-static --disable-frontend --enable-nasm --with-pic >/dev/null \
    && make -j "$JOBS" >/dev/null 2>&1 && make install >/dev/null)
  echo "== FFmpeg $FFMPEG_VERSION (nur Audio, LGPL)"
  fetch "https://ffmpeg.org/releases/ffmpeg-$FFMPEG_VERSION.tar.xz" "$SRC/ffmpeg.tar.xz"
  tar xJf "$SRC/ffmpeg.tar.xz" -C "$SRC"
  (cd "$SRC/ffmpeg-$FFMPEG_VERSION" && ./configure --prefix=/usr --cc="$CC" --cxx="$CXX" --ld="$CC" --strip="$STRIP" \
      ${AR:+--ar="$AR"} ${NM:+--nm="$NM"} ${RANLIB:+--ranlib="$RANLIB"} \
      --extra-cflags="-I$PREFIX/include $CFLAGS" --extra-ldflags="-L$PREFIX/lib" \
      --disable-autodetect --disable-everything --disable-network --disable-doc --disable-debug \
      --disable-ffplay --disable-ffprobe --disable-avdevice --disable-swscale \
      --enable-libmp3lame --enable-protocol=file,pipe \
      --enable-demuxer=wav,w64,mp3,flac,ogg,mov,aac,matroska,aiff,caf \
      --enable-decoder='pcm_*,mp3,mp3float,flac,vorbis,opus,aac,alac' \
      --enable-parser=mpegaudio,flac,vorbis,opus,aac --enable-bsf=aac_adtstoasc \
      --enable-encoder=libmp3lame,pcm_s16le,pcm_s24le,pcm_f32le --enable-muxer=mp3,wav,null \
      --enable-filter=aresample,aformat,anull,atempo,loudnorm,atrim,volume,abuffer,abuffersink >/dev/null \
    && sed -i "/FFMPEG_CONFIGURATION/{s#$CACHE#.#g;s#$(dirname "$CC")/##g}" config.h \
    && make -j "$JOBS" ffmpeg >/dev/null 2>&1)
  mkdir -p "$CACHE/ffmpeg"
  cp "$SRC/ffmpeg-$FFMPEG_VERSION/ffmpeg" "$CACHE/ffmpeg/ffmpeg"
  cp "$SRC/ffmpeg-$FFMPEG_VERSION/COPYING.LGPLv2.1" "$CACHE/ffmpeg/LICENSE.txt"
  cp "$SRC/lame-$LAME_VERSION/COPYING" "$CACHE/ffmpeg/LICENSE-lame.txt"
  "$CACHE/ffmpeg/ffmpeg" -hide_banner -version | head -1
fi

if wants tesseract; then
  echo "== Tesseract $TESSERACT_TAG"
  clone madler/zlib "$ZLIB_TAG" "$SRC/zlib"
  clone pnggroup/libpng "$LIBPNG_TAG" "$SRC/libpng"
  clone DanBloomberg/leptonica "$LEPTONICA_TAG" "$SRC/leptonica"
  clone tesseract-ocr/tesseract "$TESSERACT_TAG" "$SRC/tesseract"
  cmake_static zlib -DZLIB_BUILD_EXAMPLES=OFF
  rm -f "$PREFIX"/lib/libz.so*
  cmake_static libpng -DPNG_SHARED=OFF -DPNG_TESTS=OFF -DPNG_TOOLS=OFF -DZLIB_LIBRARY="$PREFIX/lib/libz.a" -DZLIB_INCLUDE_DIR="$PREFIX/include"
  cmake_static leptonica -DBUILD_PROG=OFF -DENABLE_GIF=OFF -DENABLE_JPEG=OFF -DENABLE_TIFF=OFF -DENABLE_WEBP=OFF -DENABLE_OPENJPEG=OFF \
    -DENABLE_PNG=ON -DENABLE_ZLIB=ON -DZLIB_LIBRARY="$PREFIX/lib/libz.a" -DZLIB_INCLUDE_DIR="$PREFIX/include" \
    -DPNG_LIBRARY="$PREFIX/lib/libpng16.a" -DPNG_PNG_INCLUDE_DIR="$PREFIX/include"
  cmake_static tesseract -DBUILD_TRAINING_TOOLS=OFF -DBUILD_TESTS=OFF -DDISABLE_CURL=ON -DDISABLE_ARCHIVE=ON -DDISABLE_TIFF=ON \
    -DGRAPHICS_DISABLED=ON -DENABLE_NATIVE=OFF -DOPENMP_BUILD=OFF -DINSTALL_CONFIGS=ON -DLeptonica_DIR="$PREFIX/lib/cmake/leptonica" \
    -DZLIB_LIBRARY="$PREFIX/lib/libz.a" -DZLIB_INCLUDE_DIR="$PREFIX/include" \
    -DPNG_LIBRARY="$PREFIX/lib/libpng16.a" -DPNG_PNG_INCLUDE_DIR="$PREFIX/include" \
    -DCMAKE_EXE_LINKER_FLAGS="-static-libstdc++ -static-libgcc"
  mkdir -p "$CACHE/tesseract/tessdata"
  cp "$PREFIX/bin/tesseract" "$CACHE/tesseract/tesseract"
  "$STRIP" "$CACHE/tesseract/tesseract"
  cp "$SRC/tesseract/LICENSE" "$CACHE/tesseract/LICENSE.txt"
  cp "$SRC/leptonica/leptonica-license.txt" "$CACHE/tesseract/LICENSE-leptonica.txt"
  cp -r "$SRC/tesseract/tessdata/configs" "$SRC/tesseract/tessdata/tessconfigs" "$CACHE/tesseract/tessdata/" 2>/dev/null || true
  find "$CACHE/tesseract/tessdata" -name 'Makefile*' -delete
  "$CACHE/tesseract/tesseract" --version | head -1
fi

if wants tessdata; then
  echo "== Sprachdaten"
  T=$CACHE/tesseract/tessdata
  mkdir -p "$T"
  for lang in deu eng; do fetch "https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/main/$lang.traineddata" "$T/$lang.traineddata"; done
  for lang in osd fra spa por rus chi_sim hin ara ben urd; do
    fetch "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" "$T/$lang.traineddata"
  done
  ls "$T"/*.traineddata | wc -l
fi

if wants sdocx; then
  echo "== $SDOCX_TAG"
  clone twangodev/sdocx "$SDOCX_TAG" "$SRC/sdocx"
  # keine Ordnernamen des Baurechners in die Datei schreiben
  (cd "$SRC/sdocx" && RUSTFLAGS="-C linker=$CC -C strip=symbols --remap-path-prefix=${CARGO_HOME:-$HOME/.cargo}=/cargo --remap-path-prefix=$SRC=/src" \
    cargo build -q --release --locked -p sdocx-cli)
  mkdir -p "$CACHE/sdocx"
  cp "$SRC/sdocx/target/release/sdocx" "$CACHE/sdocx/sdocx-cli" 2>/dev/null || cp "$SRC/sdocx/target/release/sdocx-cli" "$CACHE/sdocx/sdocx-cli"
  cp "$SRC/sdocx/LICENSE" "$CACHE/sdocx/LICENSE.txt"
  "$CACHE/sdocx/sdocx-cli" --version
fi

if wants uv; then
  echo "== uv $UV_VERSION"
  base=https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-x86_64-unknown-linux-musl.tar.gz
  fetch "$base" "$SRC/uv.tar.gz"
  fetch "$base.sha256" "$SRC/uv.sha256"
  echo "$(cut -d' ' -f1 "$SRC/uv.sha256")  $SRC/uv.tar.gz" | sha256sum -c --quiet
  mkdir -p "$CACHE/uv"
  tar xzf "$SRC/uv.tar.gz" -C "$CACHE/uv" --strip-components=1 uv-x86_64-unknown-linux-musl/uv
  for l in APACHE MIT; do fetch "https://raw.githubusercontent.com/astral-sh/uv/$UV_VERSION/LICENSE-$l" "$CACHE/uv/LICENSE-$l.txt"; done
  "$CACHE/uv/uv" --version
fi

if wants x11; then
  # aus Ubuntu 20.04: laufen ab glibc 2.17 und suchen die Tastaturdaten unter /usr/share/X11 (wichtig für Akzenttasten)
  echo "== X11-Hilfsbibliotheken"
  mkdir -p "$SRC/x11" "$CACHE/x11"
  while read -r sum path; do
    f=$SRC/x11/$(basename "$path")
    fetch "http://archive.ubuntu.com/ubuntu/pool/$path" "$f"
    echo "$sum  $f" | sha256sum -c --quiet
    dpkg-deb -x "$f" "$SRC/x11/root"
  done <<'LIST'
c9b5d1ad4af57397b1bd77e0a92750e34419def134c0282a0836ae9efc07cf64 universe/x/xcb-util-cursor/libxcb-cursor0_0.1.1-4ubuntu1_amd64.deb
03cf5acb68f7d6bffa378f9d30e8d519ee3e5b10340df741af8c0d8bbaf5d3d4 main/x/xcb-util-wm/libxcb-icccm4_0.4.1-1.1_amd64.deb
4002be5159fe91fcfbc6cdb68871163dbfd5c1092341bb51f26079e25b421d92 main/x/xcb-util-image/libxcb-image0_0.4.0-1build1_amd64.deb
6cfbd86d2e1c66d2d8d0a6a17f27f0b825fc0d595647674714a2926a616bdae6 main/x/xcb-util-keysyms/libxcb-keysyms1_0.4.0-1build1_amd64.deb
508da595aaca39deb9ab09e3aad5619ad7b7703032413d39a226a72a28f36765 main/libx/libxcb/libxcb-randr0_1.14-2_amd64.deb
5486323b1a43b8d4d1f19986fac99a25c00676cd5596926d973e4966c8f05a84 main/x/xcb-util-renderutil/libxcb-render-util0_0.3.9-1build1_amd64.deb
d5423de927f855b1a266b9b66e16e4ae9e067664c9337b5aaf57fb98b4791647 main/libx/libxcb/libxcb-render0_1.14-2_amd64.deb
d6699f1b0182e7175ec4df6dfd26d91a4b4cbf9fd6ab16b7b430aca1bd54092f main/libx/libxcb/libxcb-shape0_1.14-2_amd64.deb
776c691acd4fcdad314f0f09c98927a608cbc422007ce0f0c88e9d6711773217 main/libx/libxcb/libxcb-shm0_1.14-2_amd64.deb
d79b16f888b16031cfc25bbf6f92b404f421d7965e625cede4825b15aa795e6e main/libx/libxcb/libxcb-sync1_1.14-2_amd64.deb
83f9a455c8c6e787fcad27a84108704c7aa7669405f2af097cd25cfeeb10d82a main/x/xcb-util/libxcb-util1_0.4.0-0ubuntu3_amd64.deb
9fbb1bbb105749359d99580bd388bcfec472cf3c6ff7f3b353ee78e61ec1bb81 main/libx/libxcb/libxcb-xfixes0_1.14-2_amd64.deb
5c6c70c8da204c422807d7b19d415d7168bbf79f22696339b091d5a96ad5fe57 main/libx/libxcb/libxcb-xinerama0_1.14-2_amd64.deb
300c205cf611ce1cfae89fb490c7aeec297aea0ccb82ea15d9941078a09882e3 main/libx/libxcb/libxcb-xkb1_1.14-2_amd64.deb
7c4b5d4a025a1ba37439a89dcf9f51ed031e038555759ce745072976b4f7b743 main/libx/libxcb/libxcb-glx0_1.14-2_amd64.deb
b704ce1751dd938025b88a84c4054d4f36651661e473efeb3da8ed39aaf05868 main/libx/libxkbcommon/libxkbcommon0_0.10.0-1_amd64.deb
929d5e4ee88d6f5f3b09e238ffae60d667e4c9c4731a0210227b092fc578c6ac main/libx/libxkbcommon/libxkbcommon-x11-0_0.10.0-1_amd64.deb
LIST
  cp -L "$SRC"/x11/root/usr/lib/x86_64-linux-gnu/*.so.[0-9] "$CACHE/x11/"
  ls "$CACHE/x11" | wc -l
fi

if wants appimage; then
  echo "== AppImage-Laufzeit"
  fetch https://github.com/AppImage/type2-runtime/releases/download/$APPIMAGE_RUNTIME/runtime-x86_64 "$CACHE/appimage-runtime-x86_64"
  echo "$APPIMAGE_SHA256  $CACHE/appimage-runtime-x86_64" | sha256sum -c --quiet
fi
if wants opencv; then
  # Die Handschrifterkennung (RapidOCR) braucht nur Bildfunktionen. Das fertige Paket bringt Video-Codecs, OpenBLAS und
  # neuronale Netze mit; ohne sie wird jedes Linux-Paket rund 30 MB kleiner.
  echo "== OpenCV $OPENCV_VERSION (nur Bildfunktionen)"
  clone opencv/opencv "$OPENCV_VERSION" "$SRC/opencv"
  VENV=$SRC/opencv-python
  [ -x "$VENV/bin/python" ] || { uv venv -q --python 3.12 "$VENV" && uv pip install -q --python "$VENV/bin/python" 'numpy>=2'; }
  py() { "$VENV/bin/python" -c "import sys, sysconfig, numpy; print($1)"; }
  OFF=()
  for o in WITH_{FFMPEG,GSTREAMER,V4L,1394,GTK,OPENCL,IPP,ITT,LAPACK,EIGEN,PROTOBUF,ADE,TIFF,WEBP,OPENJPEG,JASPER,OPENEXR,AVIF,JPEGXL,QUIRC,VA,VA_INTEL,OBSENSOR} \
      BUILD_{TESTS,PERF_TESTS,EXAMPLES,opencv_apps,JAVA,opencv_python2}; do OFF+=("-D$o=OFF"); done
  # Ausgabe als einzelnes Modul ohne den Python-Lader von OpenCV, der LD_LIBRARY_PATH verändert
  LDFLAGS="-static-libstdc++ -static-libgcc" cmake -S "$SRC/opencv" -B "$SRC/opencv/build" -DCMAKE_BUILD_TYPE=Release \
    -DBUILD_LIST=core,imgproc,imgcodecs,python3 -DBUILD_SHARED_LIBS=OFF -DBUILD_ZLIB=ON -DBUILD_PNG=ON -DBUILD_JPEG=ON \
    -DCPU_BASELINE=SSE3 -DCPU_DISPATCH=SSE4_2,AVX2 "${OFF[@]}" -DOPENCV_SKIP_PYTHON_LOADER=ON -DBUILD_opencv_python3=ON \
    -DPYTHON3_EXECUTABLE="$VENV/bin/python" -DPYTHON3_INCLUDE_DIR="$(py "sysconfig.get_path('include')")" \
    -DPYTHON3_LIBRARY="$(py "sysconfig.get_config_var('LIBDIR') + '/' + sysconfig.get_config_var('INSTSONAME')")" \
    -DPYTHON3_NUMPY_INCLUDE_DIRS="$(py 'numpy.get_include()')" >/dev/null 2>&1
  # Pfade des Baurechners entfernen: aus der eingebauten Versionsangabe und der Suche nach Beispieldateien
  find "$SRC/opencv/build" -name version_string.tmp -o -name version_string.inc -o -name opencv_data_config.hpp | xargs -r sed -i "s#$CACHE#.#g;s#$(dirname "$CC")/##g"
  cmake --build "$SRC/opencv/build" -j "$JOBS" --target opencv_python3 >/dev/null
  mkdir -p "$CACHE/wheels"
  rm -f "$CACHE"/wheels/opencv_python_headless-*.whl
  "$VENV/bin/python" - "$SRC/opencv" "$OPENCV_VERSION" "$CACHE/wheels" "$STRIP" <<'PY'
import base64, hashlib, subprocess, sys, zipfile
from pathlib import Path

src, version, out, strip = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4]
module = next((src / "build/lib/python3").glob("cv2*.so"))
subprocess.run([strip, "--strip-unneeded", str(module)], check=True)
subprocess.run(["patchelf", "--remove-rpath", str(module)], check=True)
tag = "cp312-cp312-linux_x86_64"
info = f"opencv_python_headless-{version}.dist-info"
files = {
    module.name: module.read_bytes(),
    f"{info}/METADATA": f"Metadata-Version: 2.1\nName: opencv-python-headless\nVersion: {version}\nLicense: Apache-2.0\nRequires-Dist: numpy>=2\n".encode(),
    f"{info}/WHEEL": f"Wheel-Version: 1.0\nGenerator: prepare_tools.sh\nRoot-Is-Purelib: false\nTag: {tag}\n".encode(),
    f"{info}/LICENSE.txt": (src / "LICENSE").read_bytes(),
}
digest = lambda b: base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip("=")
record = "".join(f"{n},sha256={digest(b)},{len(b)}\n" for n, b in files.items()) + f"{info}/RECORD,,\n"
with zipfile.ZipFile(out / f"opencv_python_headless-{version}-{tag}.whl", "w", zipfile.ZIP_DEFLATED) as z:
    for name, data in {**files, f"{info}/RECORD": record.encode()}.items():
        z.writestr(name, data)
print(module.name, round(module.stat().st_size / 2**20, 1), "MB")
PY
fi

# Compiler außerhalb von /usr tragen ihren Bibliotheksordner ein; auf anderen Rechnern gibt es ihn nicht
for f in "$CACHE"/ffmpeg/ffmpeg "$CACHE"/tesseract/tesseract "$CACHE"/sdocx/sdocx-cli; do
  [ -f "$f" ] && command -v patchelf >/dev/null && patchelf --remove-rpath "$f"
done
echo "Werkzeuge in $CACHE"
