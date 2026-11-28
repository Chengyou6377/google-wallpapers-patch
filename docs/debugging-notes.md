# Debugging notes — how each conclusion was reached (and the wrong turns)

Kept because the **wrong turns** are the useful part. If you're debugging a similar
"app opens but shows nothing" problem, these are the traps that ate the most time.

---

## Trap 1: "Two devices have corrupted `framework.jar`" — a parser bug

While chasing `NoSuchMethodError: No static method getWindowCornerRadius(...)`, the system
dex was hand-parsed and produced alarming numbers:

```
methods=62214  method.class_idx >= types: 18151
fields =32078  field.class_idx  >= types: 13797
```

i.e. "30% of the method ID table points at non-existent types". Two completely different
devices (Xiaomi 14 / Android 16 and HiBy R4 / Android 12) showed the same *ratio*, which was
read as "someone modified both devices". Conclusion: firmware corruption, maybe recommend a
reflash.

**It was a stride bug.** `method_id_item` is **8 bytes**:

```
struct method_id_item { ushort class_idx; ushort proto_idx; uint name_idx; }
```

Reading it with a **4-byte stride** lands mid-entry and produces garbage that looks exactly
like out-of-range indices. Re-scanned correctly:

```
DisplayInfo methods in classes4.dex: 34 entries, 0 bad indices
ScreenDecorationsUtils: <init>, getWindowCornerRadius, supportsRoundedCornersOnWindows
```

Both devices were completely healthy. The method really was present.

**Lessons**

1. `NoSuchMethodError` can mean "blocked by hidden-API policy", not "missing". grep the
   logcat line containing `(blocked, linking, denied)` *first* — it takes ten seconds and
   saves a day.
2. Never trust a hand-rolled dex parser before cross-checking with `baksmali`/`androguard`.
3. A suspiciously round pattern across unrelated devices usually means your tool is wrong,
   not that both devices were hacked the same way.

---

## Trap 2: blaming the ROM's `PackageManager`

One `pm install` (of a re-signed build) took down `system_server`:

```
*** FATAL EXCEPTION IN SYSTEM PROCESS: PackageManager
java.lang.NullPointerException: Attempt to invoke interface method
  'java.util.List AndroidPackage.getRequestedPermissions()' on a null object reference
    at PermissionManagerService.grantRuntimePermissionInternal(PermissionManagerService.java:5287)
    at PackageManagerService.handlePackagePostInstall(PackageManagerService.java:6189)
```

This was read as "the device's PM is also broken". It wasn't — it was a one-off from
installing an odd, partially-repackaged APK. `adb reboot` recovered the device every time,
and after that a cleanly repacked+signed APK installed fine.

**Lesson**: after a `system_server` crash, verify with a *known-good* install before
concluding the component is broken.

---

## Trap 3 (the expensive one): an empty list that wasn't empty

Symptom: tap *Change wallpaper* → the category page renders its chrome (title bar, a
`RecyclerView` with id `category_grid`), but the list has **zero children**.

Everything looked like a data problem:

- network was fine,
- the partner resource package was installed and detected,
- `fetchCategories()` was clearly running (stack traces appeared).

Resolution came from decompiling the fragment that owns the view:

```java
// CategorySelectorFragment.onCreateView()
if (!isDeepLink(getActivity().getIntent())) {
    host.fetchCategories();
}
```

The whole session had been launching the app through `DeepLinkActivity` with
`https://g.co/wallpaper`, because that was the most convenient `am start` one-liner.
`isDeepLink()` sees the URL, returns `true`, and the fetch is skipped — silently, with no
error anywhere. Launching with `SET_WALLPAPER` immediately produced 20+
`onCategoryReceived` callbacks and the full category grid.

**Lessons**

1. Before blaming the data source, verify your *entry point* isn't on a special code path.
   Deep links, `MAIN` activities, and `SET_WALLPAPER` can diverge early and quietly.
2. "Nothing in logcat" is a signal about the *code path*, not just about success.
3. Instrument with a one-line `Log.d` in the actual callback before building theories.
   A full round of patch → sign → install → observe costs about two minutes and settles
   arguments that reasoning cannot.

### Corollary: instrument correctly

The first instrumentation attempt crashed the app with:

```
java.lang.VerifyError: Verifier rejected class WallpaperPickerDelegate$6:
  cannot access instance field ...this$0 from object of type String
```

Because in a `.registers 3` method with two parameters, `p0` *is* `v1` — writing
`const-string v1, "tag"` overwrites `this`. The method must first grow to `.registers 4`.
(On the bright side, the resulting stack trace proved `fetchCategories() → initialize() →
populateCategories()` was executing, which was exactly the missing evidence.)

---

## Useful one-liners

```bash
# is the failure a hidden-API denial?
adb logcat -d | grep -i "blocked, linking, denied"

# what does the app think the intent is?
adb shell dumpsys activity activities | grep -E "mResumedActivity|intent="

# does this view actually have children?
adb shell uiautomator dump /sdcard/ui.xml && adb shell cat /sdcard/ui.xml | tr '<' '\n<' | grep -c 'class='

# which resource id does a class reference?
# 1) get the id
#    (androguard) a.get_res_id_by_key(pkg, 'id', 'category_grid')
# 2) grep the smali for it as 0x7f......
grep -rn "0x7f09007f" smali_out/

# who registers the launcher partner broadcast?
adb shell cmd package query-receivers -a com.android.launcher3.action.PARTNER_CUSTOMIZATION

# read an APK's manifest without installing anything
python3 -c "from androguard.core.axml import AXMLPrinter; ..."
```
