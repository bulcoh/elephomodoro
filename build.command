#!/bin/bash
# 더블클릭 → 독립 실행형 ElePhomodoro.app 빌드 (dist 폴더에 생성 + /Applications 설치)
cd "$(dirname "$0")"
PY=/opt/homebrew/bin/python3.13

# 안정 버전 파이썬 3.13 준비 (py2app은 3.15에서 깨짐)
if [ ! -x "$PY" ]; then
  echo "파이썬 3.13 설치 중..."
  brew install python@3.13 || { echo "brew 설치 실패"; read -n1; exit 1; }
fi

# 3.13 전용 venv (없거나 깨졌으면 새로 생성)
if ! venv313/bin/pip --version >/dev/null 2>&1; then
  rm -rf venv313
  "$PY" -m venv venv313 || { echo "venv 생성 실패"; read -n1; exit 1; }
fi
source venv313/bin/activate
pip install -q py2app pyobjc-framework-Cocoa pyobjc-framework-WebKit || exit 1

# py2app ↔ 최신 setuptools 호환 패치
python - <<'PYEOF'
import re, glob, os, py2app
d = os.path.dirname(py2app.__file__)
for f in glob.glob(d + "/**/*.py", recursive=True):
    t = open(f).read()
    n = re.sub(r"(spawn\([^()\n]*?),\s*verbose\s*=\s*[\w.]+\s*\)", r"\1)", t)
    if n != t:
        open(f, "w").write(n)
        print("patched", f)
PYEOF

# logo.png → icon.icns 자동 변환 (logo.png 없으면 건너뜀)
rm -f icon.icns
if [ -f logo.png ]; then
  rm -rf icon.iconset && mkdir icon.iconset
  for s in 16 32 128 256 512; do
    sips -z $s $s logo.png --out icon.iconset/icon_${s}x${s}.png >/dev/null
    sips -z $((s*2)) $((s*2)) logo.png --out icon.iconset/icon_${s}x${s}@2x.png >/dev/null
  done
  iconutil -c icns icon.iconset -o icon.icns && echo "아이콘 변환 완료"
  rm -rf icon.iconset
fi

rm -rf build dist
python setup.py py2app || { echo "빌드 실패 - 위 에러를 복사해서 보내주세요"; read -n1; exit 1; }

APP_DIST="$PWD/dist/ElePhomodoro.app"
pkill -f ElePhomodoro 2>/dev/null
rm -rf /Applications/ElePhomodoro.app
cp -R "$APP_DIST" /Applications/
xattr -cr /Applications/ElePhomodoro.app 2>/dev/null
echo "앱 크기: $(du -sh "$APP_DIST" | cut -f1)"

# 실행 테스트 (실패하면 진짜 에러를 보여줌)
/Applications/ElePhomodoro.app/Contents/MacOS/ElePhomodoro >/tmp/elephomodoro.log 2>&1 &
PID=$!
sleep 4
if kill -0 $PID 2>/dev/null; then
  echo "✅ 실행 성공! 메뉴바를 확인하세요. dist/ElePhomodoro.app 이 독립 실행형 앱입니다."
else
  echo "❌ 실행 실패. 아래 에러를 복사해서 보내주세요:"
  tail -30 /tmp/elephomodoro.log
fi
read -n1 -p "아무 키나 누르면 닫힙니다"
