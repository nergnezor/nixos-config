#!/usr/bin/env bash
set -euo pipefail
unset LD_LIBRARY_PATH
here=$(cd "$(dirname "$0")" && pwd)
: "${NDK:?Set NDK to the LLVM bin directory of Android NDK 29}"
export PATH="$NDK:$PATH"
export CC="$NDK/aarch64-linux-android29-clang"
export AR=llvm-ar RANLIB=llvm-ranlib NM=llvm-nm
jobs=${JOBS:-10}
lame=$(realpath "$1")
source_tree=$(realpath "$2")
work=$(mktemp -d "$PWD/rog-build.XXXXXXXX")
echo "$work"
cd "$work"
cp "$here"/{ffmpeg,native.py} .
"$CC" -O2 "$here/runner.c" -o runner
mkdir hdr-lame
echo "3df5124d5ad3a98312ffd7ba6a9b36230e4f8a3e66d3ce0f425e336c32d216eb  $lame" | sha256sum -c
tar xf "$lame" --strip-components=1 -C hdr-lame
(
  cd hdr-lame
  CFLAGS="-O3 -fPIC" ./configure --host=aarch64-linux-android --disable-shared \
    --enable-static --disable-frontend --disable-decoder --disable-gtktest \
    --prefix="$work/hdr-audio"
  make -j"$jobs"
  make install
)

if [[ -d "$source_tree" ]]; then
  cp -a "$source_tree" src
else
  echo "f8fefe98e57cb02b884bc67b843712071b7c652822b86786fd64da7e015e4078  $source_tree" | sha256sum -c
  mkdir src
  tar xf "$source_tree" --strip-components=1 -C src
  (
    cd src
    patch -p1 < "$here/android.patch"
    ./configure --enable-cross-compile --target-os=android --arch=aarch64 --cpu=armv8-a \
      --cc="$CC" --cxx="$NDK/aarch64-linux-android29-clang++" --ar="$NDK/llvm-ar" \
      --nm="$NDK/llvm-nm" --ranlib="$NDK/llvm-ranlib" --strip="$NDK/llvm-strip" \
      --sysroot="$NDK/../sysroot" --disable-autodetect --enable-mediacodec --enable-jni \
      --enable-zlib --enable-pthreads --disable-doc --disable-debug --disable-ffplay \
      --disable-ffprobe --disable-shared --enable-static --disable-vulkan --disable-outdevs \
      --disable-indevs --enable-indev=lavfi
  )
fi

cd src
# Jellyfin ships the Dolby Vision helpers in patch 0004 and the NEON filter in 0053.
for f in debian/patches/{0004,0053}*
do
    awk '/^Index: / {show=$2~/libavfilter\/colorspace\.[ch]$/} show' "$f" | patch -p1
done
awk '/^Index: / {show=$2~/libavfilter\/(aarch64\/)?vf_tonemapx/} show' debian/patches/0053* | patch -p1
sed -i '/CONFIG_TONEMAP_FILTER)/a OBJS-$(CONFIG_TONEMAPX_FILTER) += vf_tonemapx.o' libavfilter/Makefile
echo 'OBJS-$(CONFIG_TONEMAPX_FILTER) += aarch64/vf_tonemapx_intrin_neon.o' >> libavfilter/aarch64/Makefile
sed -i '/extern const FFFilter ff_vf_tonemap;/a extern const FFFilter ff_vf_tonemapx;' libavfilter/allfilters.c
sed -i '/&ff_vf_tonemap,/a\    \&ff_vf_tonemapx,' libavfilter/filter_list.c
sed -i '/&ff_aac_encoder,/a\    \&ff_libmp3lame_encoder,' libavcodec/codec_list.c
printf '\nCFLAGS += -I%s/include\nEXTRALIBS-avcodec += %s/lib/libmp3lame.a\n' \
  "$work/hdr-audio" "$work/hdr-audio" >>ffbuild/config.mak
make -j"$jobs" CONFIG_TONEMAPX_FILTER=yes CONFIG_LIBMP3LAME_ENCODER=yes ffmpeg
cp ffmpeg ../ffmpeg-android
cd ..
sha256sum ffmpeg ffmpeg-android native.py runner
