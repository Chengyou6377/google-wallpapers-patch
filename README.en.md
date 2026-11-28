# Google Wallpapers on non-Pixel Android

**Language: [中文](README.md) · English (this page)**

> ### ⚠️ AI-generated repository
>
> **Every file here was written by an AI coding agent**, during a single interactive
> debugging session, under a human operator's direction. The human supplied the device,
> the observations and the screenshots, and kept saying "that didn't work, try again"; the
> agent wrote the prose, the script and the analysis.
>
> **The operator does not read English.** This file has therefore never been proofread by a
> human — it is exactly as the agent wrote it. Only the Chinese version
> ([README.md](README.md), the default page) was reviewed by the operator. If the two versions ever
> disagree, the Chinese one is the reviewed text.
>
> Read `patch/apply_patch.py` before you run it. It modifies an APK on your machine and
> re-signs it. If something looks wrong, it probably is.

> **Scope:** all of this was actually worked out on **Android 12**, against Google Wallpapers
> `12-7813233`. The mechanisms involved are not version-specific, so the approach should carry
> over to newer releases — see [Beyond Android 12](#beyond-android-12) — but offsets, class
> names and version numbers will differ.

Making the **Pixel system build** of Google Wallpapers (`12-7813233`) actually usable on
an OEM Android 12 device — categories, wallpaper grid, preview and *Set wallpaper* all working.

Written after getting it running on a **HiBy R4** music player
(Android 12 / SDK 31, `HiBy/R4/R4:12/SKQ1.211006.001`), a device that is about as far
from a Pixel as you can get.

> **No Google binaries are distributed here.** This repo contains a documentation write-up
> and a script that patches *your own* copy of the APK locally. See [Legal](#legal).

---

## Who this is for

**AOSP-based or vendor-modified Android builds that have deleted
`com.google.android.apps.wallpaper` or `com.android.wallpaper`.**

The first is Google's wallpaper picker; the second is AOSP's own. When a ROM builder removes
them, **the gallery is the only place left where you can set a wallpaper**: you cannot give the
lock screen and the home screen different wallpapers, and the Monet (dynamic colour) palette
cannot be changed either (Android 13 or newer only).

This repository puts the app back on such a build and makes it actually usable.

Two caveats matter, so they are stated up front:

- **It does not restore system integration.** The app still has no launcher icon, so you
  start it through `adb` or a shortcut tool (see [Launch](#4-launch)). Vendor entry points —
  Settings → Wallpaper, long-press the home screen — may keep routing to the vendor picker;
  this patch does not change that.
- **The framework APIs have to actually be there.** It works on an Android 12 build whose
  framework is reasonably complete (the HiBy R4 qualifies). It does **not** help on a build
  where the APIs themselves are missing — e.g. MIUI on Android 16, where the app installs but
  is unusable.

If you are on a Pixel, or your device already ships a working "Wallpaper & style" app,
you do not need any of this.

---

## TL;DR

Three independent things had to be fixed. Any one of them alone leaves you with a
wallpaper picker that opens but shows nothing:

| # | Problem | Fix |
|---|---|---|
| 1 | Crash on category page: `ClassCastException: ViewRootImpl cannot be cast to View` | [`patch/apply_patch.py`](patch/apply_patch.py) |
| 2 | Crash on `ScreenDecorationsUtils.getWindowCornerRadius` (hidden API blacklist) | `settings put global hidden_api_policy 1` |
| 3 | Category list is empty because **you launched it wrong** | launch with `SET_WALLPAPER`, **not** the `g.co/wallpaper` deep link |

Problem 3 is the one that cost the most time, and it is entirely self-inflicted.
It is also the one nobody blogs about. Read [The deep-link trap](#the-deep-link-trap).

---

## Tested on

Everything below was verified on exactly one device. Your mileage may vary wildly.

**The device that works**

| | |
|---|---|
| Device | HiBy R4 music player (a music player, not a phone) |
| Build fingerprint | `HiBy/R4/R4:12/SKQ1.211006.001/eng.HiBy.20261111.122516:user/dev-keys` |
| Android | 12 (SDK 31), `ro.build.type=user`, `ro.debuggable=0` |
| Display | 750×1334, density 320 (override 272) |
| Launcher | `com.android.launcher3` (Quickstep) |
| App under test | Google Wallpapers `12-7813233`, versionCode `200000201`, signature `f4a4` |
| Result | categories, wallpaper grid, preview and *Set wallpaper* all functional, zero crashes |

**Other devices checked (as reference only)**

| Device | Android | Notes |
|---|---|---|
| Sony NW-A300 music player (Walkman) | 14 (SDK 34) | Ships the same `com.google.android.apps.wallpaper` **preinstalled by Sony as a system app** (`/system_ext/priv-app/Wallpaper`), at `14-11504307`, **minSdk 34** — cannot be installed on Android 12, so it is only useful as a reference. Same signing key (`f4a4`), same Pixel-derived code, also lacking `com.google.android.apps.wallpaper.nexus`. |
| Xiaomi 14 | 16 (SDK 36) | Ran **`16`** (versionCode `200000300`, minSdk/targetSdk 36, installed via `com.miui.packageinstaller`) — not v12. Crashes on launch with `NoSuchMethodError: No direct method <init>()V in class Landroid/view/DisplayInfo;`, thrown from `DisplayUtils.getRealSize` → `isLargeScreenDevice` → `CustomizationPickerActivity.onCreate`. The hidden-API switch was never tried on that device, so this was not pursued. |

**Not tested at all:** Pixel devices (they don't need any of this),
AOSP/GrapheneOS-style ROMs, OEM builds on Android 13 or 15, tablets, foldables.
If the patch or the `SET_WALLPAPER` entry point behaves differently for you, an issue
with your device's exact build string would be genuinely useful.

---

## The problem in detail

### Why not just install it from the Play Store?

The Play Store version of `com.google.android.apps.wallpaper` tops out at **`10-6793674`**
(versionCode `200000010`, 2020-era UI). The nice "Wallpaper & style" UI people want is
**`12-7813233`** (versionCode `200000201`), which is distributed as the **Pixel system image
build**, not through Play.

That creates a nasty trap: because `200000201 > 200000010`, Play believes your sideloaded
v12 is *newer* than anything it has and shows **only "Uninstall"** — never "Update".
So "just update from Play and you'll get the new UI" is impossible.

Version map (verified page by page on APKMirror):

| Version | Channel | minSdk | Signatures available |
|---|---|---|---|
| `10-6793674` | Play Store | 29 | `f4a4` **and** `c0bf` |
| `12-7813233` | Pixel system image | 31 | `f4a4` (no `c0bf` build found) |
| `14-…` (Sony etc.) | OEM preinstall | 34 | `f4a4` |

Signature `f4a4` = `SHA-1 f4a4a9d05423b1b691f5aab612d5cec91ae65389` (`CN=wallpaper_picker`).
The `c0bf` signature is **not** exclusive to v10 — other, newer releases carry it too. It is
just that no `c0bf` build of `12-7813233` was found: that release appears to ship only the
`f4a4` variant. So "grab the c0bf build of v12" got us nowhere, but not because the key itself
is old.

### Crash 1: the unchecked cast

```
java.lang.ClassCastException: android.view.ViewRootImpl cannot be cast to android.view.View
    at com.android.wallpaper.picker.CategoryFragment$5$1.run(SourceFile:41)
    at android.os.Handler.handleCallback(Handler.java:938)
```

`CategoryFragment$5$1.run()` takes the wallpaper preview `ImageView` and walks up to its
parent to attach a click listener:

```smali
invoke-virtual {p0}, Landroid/widget/ImageView;->getParent()Landroid/view/ViewParent;
move-result-object p0
check-cast p0, Landroid/view/View;          # <-- dies here
...
invoke-virtual {p0, v2}, Landroid/view/View;->setOnClickListener(...)
```

On a Pixel the parent is a `FrameLayout`. On many OEM ROMs — where the preview view ends up
as a window root — `getParent()` returns `ViewRootImpl`, which is **not** a `View`, and the
app crashes before it ever draws. The fix is to guard the cast (see below).

### Crash 2: hidden API blacklist

```
W .apps.wallpape: Accessing hidden method
  Lcom/android/internal/policy/ScreenDecorationsUtils;->getWindowCornerRadius(Landroid/content/res/Resources;)F
  (blocked, linking, denied)
E AndroidRuntime: java.lang.NoSuchMethodError: No static method getWindowCornerRadius(...)
    at com.android.systemui.shared.system.QuickStepContract.getWindowCornerRadius(SourceFile:1)
    at com.android.wallpaper.picker.WallpaperSectionView.matchDeviceShape(SourceFile:5)
```

The method **exists** on the device; it is simply on the hidden-API blacklist for this app.
Hot tip: `NoSuchMethodError` does not always mean "missing" — always check for
`(blocked, linking, denied)` in logcat before you go decompiling `framework.jar`.

```bash
adb shell settings put global hidden_api_policy 1
```

This is a global, developer-ish switch. It is not required by the v10 Play build
(targetSdk 29) — only by v12.

### The deep-link trap

This is the part that makes the picker look permanently broken when it isn't.

`CategorySelectorFragment.onCreateView()`:

```java
if (!isDeepLink(getActivity().getIntent())) {
    host.fetchCategories();          // <-- skipped entirely for deep-link launches
}
```

So if you launch with the obvious-looking deep link:

```bash
# ✗ WRONG - categories will always be empty
adb shell am start -a android.intent.action.VIEW -d 'https://g.co/wallpaper' \
  -n com.google.android.apps.wallpaper/com.android.wallpaper.picker.DeepLinkActivity
```

…`isDeepLink()` returns `true`, `fetchCategories()` is never called, `onCategoryReceived()`
is never invoked, and the category grid stays empty forever — with **zero errors in logcat**.
Meanwhile everything else (current wallpapers, previews, grid size) works fine, so it looks
like a data-source problem rather than a launch-argument problem.

Use the normal entry point instead:

```bash
# ✓ RIGHT
adb shell am start -a android.intent.action.SET_WALLPAPER \
  -n com.google.android.apps.wallpaper/com.android.customization.picker.CustomizationPickerActivity
```

then tap **Change wallpaper**.

---

## Usage

### 0. Get the APK yourself

Grab `12-7813233` (versionCode `200000201`, signature `f4a4`) from APKMirror
("Google Wallpapers" by Google LLC) or pull it from a Pixel image.
**This repo ships no APK.**

### 1. Patch it

Needs Java and three jars:

- [`baksmali.jar` / `smali.jar`](https://github.com/baksmali/smali/releases) (v2.5.x tested)
- [`uber-apk-signer.jar`](https://github.com/patrickfav/uber-apk-signer/releases) (v1.3.0 tested)

```bash
python3 patch/apply_patch.py base.apk -o base-patched.apk \
    --baksmali baksmali.jar --smali smali.jar --signer uber-apk-signer.jar
```

The produced APK is zipaligned and signed **v1+v2+v3** with a debug key.
Because the signing key changes, you **must uninstall** the original first:

```bash
adb shell pm uninstall com.google.android.apps.wallpaper
adb install base-patched.apk
```

> Consequence: Play Store can no longer update (or uninstall-cleanly) this package,
> since it is no longer Google-signed. Keep a copy of the original around.

### 2. Allow hidden APIs

```bash
adb shell settings put global hidden_api_policy 1
```

### 3. (Optional) Get the Pixel / OEM wallpaper collections

Without this step the picker still works, but only shows local categories:
**My photos / Wallpapers on device / Live wallpapers**.

To get Pixel 1 … Pixel 10, Fold and various OEM collections, install a *stub* that provides
the resource package `com.google.android.apps.wallpaper.nexus`:

<https://github.com/osmanonurkoc/OEM_Wallpaper_Images/releases>

That APK is ~893 MB because it bundles the actual JPEG drawables. It is a **resource-only**
package (`android:hasCode="false"`, zero permissions), so it is comparatively benign —
but it is big, and it is third-party. Your call.

> These stub wallpapers **cannot be fetched from the network**. They are
> `SystemStaticWallpaperInfo` entries resolved via `getIdentifier(id, "drawable", pkg)`,
> i.e. they must be drawable resources inside the APK. There is no URL-download path.
> The only genuinely network-backed category in the app is Backdrop ("Earth"), served from
> `clients3.google.com`, and it is gated on Pixel device labels
> (`com.google.android.feature.PIXEL_EXPERIENCE`, `nexus`, …) that a normal device does not have.

### 4. Launch

```bash
adb shell am start -a android.intent.action.SET_WALLPAPER \
  -n com.google.android.apps.wallpaper/com.android.customization.picker.CustomizationPickerActivity
```

**The everyday way in:** open **Settings → Wallpaper → Wallpaper & personalization**. On
near-stock Android that usually lands in this app; on ROMs where the vendor rewired the entry
it may not.

The app itself has no launcher icon (`MAIN` without `LAUNCHER`), so on those builds use the
command above, a shortcut tool, or `Activity Launcher` pointed at
`com.android.customization.picker.CustomizationPickerActivity`.

---

## What actually works

Verified on HiBy R4 (Android 12), zero crashes, `system_server` untouched:

- "Wallpaper & style" main screen — current lock/home preview, app grid
- Change wallpaper → category grid
- Category → wallpaper grid (`IndividualPickerActivity` / `IndividualPicker`)
- Wallpaper → preview → **Set wallpaper**

Entry points:

| Component | Result |
|---|---|
| `com.android.customization.picker.CustomizationPickerActivity` + `SET_WALLPAPER` | ✅ recommended |
| `.picker.CategoryPickerActivity` (MAIN, no launcher icon) | ✅ after the patch — shows current-wallpaper carousel |
| `DeepLinkActivity` + `g.co/wallpaper` | ⚠️ opens, but categories are always empty |

---

## The patch

Only one branch instruction changes. `CategoryFragment$5$1.run()` gets a register bump and a
type guard:

```diff
 .method public run()V
-    .registers 11
+    .registers 12      # frees v10 as scratch (p0 moves to v11)

     invoke-virtual {p0}, Landroid/widget/ImageView;->getParent()Landroid/view/ViewParent;
     move-result-object p0
+
+    instance-of v10, p0, Landroid/view/View;
+    if-eqz v10, :patch_skip
+
     check-cast p0, Landroid/view/View;
     ...
     invoke-virtual {p0, v2}, Landroid/view/View;->setOnClickListener(...)
+
+    :patch_skip
     return-void
```

Behaviour change: when the preview view's parent is not a `View`, the click listener is
simply not attached. You lose "tap the preview to open the picker"; the **Change wallpaper**
button still works, and nothing crashes.

`patch/apply_patch.py` applies exactly this, refuses to run if the anchors don't match
(wrong version / already patched), and re-signs.

---

## Reverting

```bash
adb shell pm uninstall com.google.android.apps.wallpaper
adb install <your original v12.apk>

# or go back to the Play build entirely
adb shell settings put global hidden_api_policy null
# then install from Play
```

---

## Beyond Android 12

Everything here was actually done on Android 12, but **higher Android releases are likely to
run into the same class of problem**: the hidden-API denial, the unguarded cast, and the
deep link that silently skips the category fetch. None of those three are Android-12-specific
mechanisms.

So if you are on Android 13, 14, 15 or 16 and the wallpaper picker is missing, opens blank, or
crashes, **this repository is probably still a useful map**: the exact smali offsets, class
names and version numbers will differ, but the order of investigation and the shape of the fix
carry over.

---

## Legal

- Google Wallpapers is proprietary software by Google LLC. This repository contains **no**
  Google code, no APKs, no extracted resources — only a script and prose.
- The script modifies a copy of an APK **on your own machine**, for interoperability on your
  own device. Whether that is acceptable where you live is your call.
- Do **not** redistribute patched APKs. That is straightforward copyright infringement and
  will also get your account nuked.
- The optional `OEM_Wallpaper_Images` stub is a third-party project by
  [@osmanonurkoc](https://github.com/osmanonurkoc), licensed GPL by its author, and the
  wallpaper artwork belongs to the respective copyright holders. Link to it; don't mirror it.
- Not affiliated with Google, Sony, or HiBy. Trademarks belong to their owners.

## License

The contents of this repository (script + documentation) are released under the MIT License —
see [LICENSE](LICENSE).
