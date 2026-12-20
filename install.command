#!/bin/bash
# 더블클릭 한 번 → /Applications/ElePhomodoro.app 설치 (py2app 없이, 용량 1MB 미만)
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/Library/Application Support/ElePhomodoro-app"
APP="/Applications/ElePhomodoro.app"

mkdir -p "$DEST"
cp "$SRC/pomodoro.py" "$DEST/pomodoro.py" || exit 1

# venv (없거나 깨졌으면 새로 생성)
if ! "$DEST/venv/bin/pip" --version >/dev/null 2>&1; then
  rm -rf "$DEST/venv"
  python3 -m venv "$DEST/venv" || { echo "venv 생성 실패"; read -n1; exit 1; }
fi
"$DEST/venv/bin/pip" install -q pyobjc-framework-Cocoa pyobjc-framework-WebKit \
  || { echo "패키지 설치 실패"; read -n1; exit 1; }

# 실행 중이면 종료, 이전 앱 삭제
pkill -f "$DEST/pomodoro.py" 2>/dev/null
rm -rf "$APP"

# 앱 껍데기 생성
mkdir -p "$APP/Contents/MacOS"
cat > "$APP/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>ElePhomodoro</string>
<key>CFBundleExecutable</key><string>ElePhomodoro</string>
<key>CFBundleIdentifier</key><string>com.ele.phomodoro</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>LSUIElement</key><true/>
</dict></plist>
PL
cat > "$APP/Contents/MacOS/ElePhomodoro" <<SH
#!/bin/bash
exec "$DEST/venv/bin/python" "$DEST/pomodoro.py"
SH
chmod +x "$APP/Contents/MacOS/ElePhomodoro"
codesign --force --deep -s - "$APP" >/dev/null 2>&1
xattr -cr "$APP" 2>/dev/null

echo "앱 크기: $(du -sh "$APP" | cut -f1)"
open "$APP"
echo "완료! 이 창은 닫아도 됩니다."
