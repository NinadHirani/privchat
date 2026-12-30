# Android release readiness (development)

This proposed maintenance change keeps protocol checks and debug builds available, but does not distribute APKs or automatically publish releases. Public release signing remains on hold pending owner verification.

Use a clean generated platform to run Flutter development checks. Never add signing material to a repository or native overlay. Older locally generated Gradle files may require a separately reviewed migration.

Before resuming public releases:
- Confirm the trusted release signing inventory and update continuity privately.
- Store verified release credentials outside source control and use restricted signing infrastructure.
- Verify existing installations and local data survive the approved upgrade path, and untrusted updates are rejected.
- Require review and explicit distribution approval. Existing release records and installed apps are unchanged by this development branch.

No signing keys have been opened, rotated, or revoked. Removing signing material from a new branch does not remove it from existing branches or history.

The source updater is disabled: no release check, automated download, installer invocation, or forced update dialog is available until verification. This does not alter existing installations or old release artifacts. Development APK checks do not publish artifacts.
