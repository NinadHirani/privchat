"""Debug-only Android emulator onboarding smoke. Does not modify physical phones."""
from __future__ import annotations
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PACKAGE = "app.privchat"
def run(*args: str, timeout: int = 45) -> str:
    result = subprocess.run(args, capture_output=True, text=True, check=True, timeout=timeout)
    return result.stdout

def choose_emulator() -> str:
    devices = [line.split() for line in run("adb", "devices").splitlines()[1:] if line.strip()]
    assert len(devices) == 1 and devices[0][0].startswith("emulator-") and devices[0][1] == "device", "Requires exactly one disposable Android emulator"
    return devices[0][0]

def test():
    serial = choose_emulator()
    def adb(*args: str, timeout=45) -> str:
        return run("adb", "-s", serial, *args, timeout=timeout)
    apk = Path("app/build/app/outputs/flutter-apk/app-debug.apk")
    assert apk.is_file(), "Debug APK missing"
    assert "Success" in adb("install", "-r", str(apk), timeout=180)
    assert "Success" in adb("shell", "pm", "clear", PACKAGE), "Could not reset disposable emulator app data"
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    adb("shell", "wm", "dismiss-keyguard")
    adb("shell", "svc", "wifi", "disable")
    adb("shell", "svc", "data", "disable")
    adb("logcat", "-c")
    assert "Status: ok" in adb("shell", "am", "start", "-W", "-n", PACKAGE + "/.MainActivity", timeout=90)

    def label(target: str, tap: bool = False):
        deadline = time.monotonic() + 100
        visible = []
        while time.monotonic() < deadline:
            try:
                adb("shell", "uiautomator", "dump", "/sdcard/privchat-smoke.xml", timeout=20)
                root = ET.fromstring(adb("shell", "cat", "/sdcard/privchat-smoke.xml"))
                visible = [value for node in root.iter("node") for value in (node.get("text", ""), node.get("content-desc", "")) if value]
                candidates = []
                for node in root.iter("node"):
                    values = [node.get("text", ""), node.get("content-desc", "")]
                    if target in values:
                        candidates.insert(0, node)
                    elif any(target in value for value in values):
                        candidates.append(node)
                if candidates:
                    if tap:
                        bounds = re.findall(r"\d+", candidates[0].get("bounds", ""))
                        assert len(bounds) == 4, "Expected visible bounds for " + target
                        x1, y1, x2, y2 = map(int, bounds)
                        adb("shell", "input", "tap", str((x1+x2)//2), str((y1+y2)//2))
                    print("PASS: " + target, flush=True)
                    return
            except (subprocess.SubprocessError, ET.ParseError):
                pass
            time.sleep(1)
        print("Visible labels:", visible[:30], flush=True)
        for command in [("shell", "dumpsys", "activity", "activities"), ("logcat", "-d", "-b", "crash"), ("logcat", "-d", "-s", "flutter", "AndroidRuntime")]:
            try:
                output = adb(*command)
                if command[0] == "shell":
                    output = "\n".join(line for line in output.splitlines() if "mResumedActivity" in line or "topResumedActivity" in line)
                print("Diagnostics:", output[-6000:], flush=True)
            except subprocess.SubprocessError as error:
                print("Diagnostic command failed:", type(error).__name__, flush=True)
        raise AssertionError("Expected onboarding element not visible: " + target)

    label("Private by design")
    label("Next", tap=True)
    label("Talk to Google Contacts")
    label("Next", tap=True)
    label("Works offline & online")
    label("Get Started", tap=True)
    label("Skip (Use offline identity only)", tap=True)
    label("Your Profile")
    assert adb("shell", "pidof", PACKAGE).strip(), "App process not running"
    crash = adb("logcat", "-d", "-b", "crash")
    assert "Process: " + PACKAGE not in crash, "App crashed during onboarding"
    adb("shell", "rm", "-f", "/sdcard/privchat-smoke.xml")
    print("PASS: debug APK launched offline and reached local profile; no sign-in, contacts, calls or permission grants.")

if __name__ == "__main__":
    test()
