#!/usr/bin/env bash
# Builds "Video Downloader.app" and "Video Downloader.dmg" on macOS.
# Run this ON the Mac - PyInstaller cannot cross-compile from Windows.
# (GitHub Actions does exactly this for Apple Silicon and Intel.)
#
#   chmod +x build_macos.sh
#   ./build_macos.sh
#
# The window is a native WKWebView (pywebview) - no Tk needed. The result is
# native for the Mac that built it: Apple Silicon -> arm64, Intel -> x86_64.
set -euo pipefail
cd "$(dirname "$0")"
NAME="Video Downloader"

echo "== Creating virtual environment (.venv) =="
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install yt-dlp imageio-ffmpeg pyinstaller pywebview mutagen certifi curl_cffi yt-dlp-ejs deno
DENO="$(python -c 'import deno; print(deno.find_deno_bin())')"

echo "== Building $NAME.app =="
pyinstaller --noconfirm --clean --windowed --name "$NAME" \
    --icon "$PWD/app_icon.icns" --osx-bundle-identifier com.ytdl.downloader \
    --add-data "$PWD/ui:ui" --add-binary "$DENO:deno" \
    --collect-all yt_dlp --collect-all imageio_ffmpeg --collect-all webview --collect-all certifi --collect-all curl_cffi --collect-all mutagen --collect-all yt_dlp_ejs \
    --exclude-module tkinter \
    --distpath dist --workpath build --specpath build \
    yt_downloader.py
codesign --force --deep --sign - "dist/$NAME.app" || true

echo "== Making $NAME.dmg =="
rm -rf dist/dmg && mkdir -p dist/dmg
cp -R "dist/$NAME.app" dist/dmg/
ln -s /Applications dist/dmg/Applications
hdiutil create -volname "$NAME" -srcfolder dist/dmg -ov -format UDZO "dist/$NAME.dmg"
rm -rf dist/dmg

echo
echo "Done: dist/$NAME.dmg - open it and drag the app into Applications."
echo "First launch: the app isn't notarized, so macOS says 'unidentified"
echo "developer' - right-click the app -> Open -> Open, once."
