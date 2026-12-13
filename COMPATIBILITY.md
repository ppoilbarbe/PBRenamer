# Backward compatibility

Operations PBRenamer performs on its own to read the configuration written by
earlier versions (or by PBPicat, which it replaces), since version 2.0.

Most recent first. Each heading gives the version that introduced the
operations below it, followed by ` - ` and the version that removed them once
they are removed. An operation removed in another version than the others of
its heading moves under a heading of its own.

## Unreleased

The `shortcuts.json` shared by every profile up to 2.7 is copied at start-up
into every profile that has no shortcuts of its own, hidden ones included,
then deleted.

## 2.2.0

The `images` section of `profile.json` (2.0 and 2.1) is split into `files` and
`viewer` when the profile is read, and dropped at the next save. Its
`use_trash` setting is not carried over.

While 1.x files remain in the configuration directory, the GUI offers to
delete them at start-up. Answering no creates `keep_v1_files` and the question
is no longer asked.

## 2.0.0

On the first start, each PBPicat catalogue is imported as a profile, together
with PBPicat's "Open with" applications and image viewer options. The PBPicat
configuration is only read; nothing is imported with a custom `--config-dir`.

On the first start, the 1.x settings (pattern presets, sidecar configuration,
last directory and toolbar state) are copied into the `default` profile. The
1.x files are left in place.
