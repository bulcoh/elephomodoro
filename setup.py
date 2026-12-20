import os
from setuptools import setup

ICON = "icon.icns" if os.path.exists("icon.icns") else None

setup(
    app=["pomodoro.py"],
    name="ElePhomodoro",
    options={"py2app": {
        "plist": {
            "CFBundleName": "ElePhomodoro",
            "CFBundleIdentifier": "com.ele.phomodoro",
            "LSUIElement": True,          # 독 아이콘 없이 상단바 전용
        },
        "includes": ["objc", "Foundation", "AppKit", "WebKit"],
        "excludes": ["tkinter", "unittest", "pydoc", "test", "numpy", "PIL"],
        "optimize": 0,
        **({"iconfile": ICON} if ICON else {}),
        "strip": True,
    }},
)
