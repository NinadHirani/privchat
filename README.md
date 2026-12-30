# Pritoy / PrivChat — offline messenger development project

A development project exploring serverless local-network messaging with a Python protocol reference and Flutter client. Android debug builds and protocol tests pass; production security, two-device delivery, and iOS behavior require further verification.

## Implemented feature areas (device verification pending)
1:1 chat · group chats (admins, add/remove, rename) · voice & video calls (WebRTC, LAN only) ·
photos / videos / documents / voice notes · location + live location · contact cards ·
status (24 h) · read receipts, typing, reactions, reply, forward, delete-for-everyone ·
disappearing messages · safety-number / QR verification · biometric app lock ·
encrypted database (SQLCipher) + encrypted media vault · screenshot blocking (Android) ·
store-and-forward outbox (messages go out automatically when the contact comes back in range).

## Development status

Use the local debug-build instructions below and synthetic data. Public APK
distribution and in-app updating are on hold while release verification is
completed. Previous release artifacts and installed applications have not
been modified or revalidated by this source change. Do not install older
builds based on this README.

See [release readiness](docs/release-readiness.md). This repository does not
claim audited production security.

## Build (needs Flutter ≥ 3.22; Android Studio; Xcode on a Mac for iOS)
```bash
cd app
flutter create --org app.privchat --project-name privchat --platforms android,ios .
python3 tool/setup_platforms.py      # overlays native code + patches gradle/plist
flutter pub get
flutter test                          # Dart crypto must match Python reference vectors
flutter run                           # on a real device (emulators can't do LAN discovery)
# iOS: cd ios && pod install && cd .. && flutter run
```

## Testing two devices
Put both phones on the same Wi-Fi or one phone's hotspot (mobile data can be OFF).
They appear under *New chat → Nearby*. Verify the safety number in *Contact info*.

The desktop test peer can also run entirely on loopback with `--bind 127.0.0.1 --no-beacon` and separate temporary seed files. Script mode reports success only after receiving matching encrypted delivery acknowledgements; no peer or missing acknowledgement returns nonzero. Run `PYTHONPATH=protocol python3 -m pytest protocol/tests -q` from the repo root for 19 protocol and two-process CLI tests. This demonstrates desktop reference interoperability, not Android-to-Android or iOS delivery.\n\nLaptop as a test peer (same network):
```bash
cd protocol && python3 tools/peer_cli.py --name Laptop
```

## Layout
| Path | What |
|---|---|
| `protocol/` | Python reference implementation, 19 tests, test vectors, CLI peer |
| `docs/PROTOCOL.md` | Wire protocol & threat model |
| `app/lib/core/` | crypto, networking, storage, services |
| `app/lib/ui/` | screens |
| `app/native_overlay/` | Kotlin (Wi-Fi Direct, foreground service) & Swift (Multipeer) |

## Limits (hard limits, not bugs)
* Range = one Wi-Fi network / hotspot (~30–50 m), Wi-Fi Direct ~100 m. No calls across a city without infrastructure.
* Android ↔ iPhone needs a shared Wi-Fi or hotspot (Apple and Google peer-to-peer radios don't interoperate).
* iOS can't keep listening in the background forever; recipients on iPhone must have the app open or recently used.
* Messages to someone out of range wait in your outbox until you're both near each other again.
