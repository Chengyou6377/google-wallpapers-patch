#!/usr/bin/env python3
"""
apply_patch.py - Make Google Wallpapers 12-7813233 run on non-Pixel Android 12 devices.

What it does
------------
The Pixel system build of "Google Wallpapers" (12-7813233, versionCode 200000201)
crashes on many OEM ROMs when it opens a category page:

    java.lang.ClassCastException: android.view.ViewRootImpl cannot be cast to android.view.View
        at com.android.wallpaper.picker.CategoryFragment$5$1.run(SourceFile:41)

`CategoryFragment$5$1.run()` calls `ImageView.getParent()` and blindly casts the
result to `View`. On ROMs whose launcher/window structure makes that ImageView a
window root, `getParent()` returns `ViewRootImpl`, which is not a `View`, and the
app dies. This script turns the blind cast into a guarded one.

Usage
-----
    python3 apply_patch.py path/to/base.apk -o base-patched.apk \
        --baksmali baksmali.jar --smali smali.jar [--signer uber-apk-signer.jar]

The APK is re-signed by the script (default: a freshly generated debug keystore,
or `uber-apk-signer.jar` if `--signer` is given). You must uninstall the original
app before installing the patched one, because the signing key changes.

You must supply your own copy of the original APK. This repository does NOT
distribute any Google binaries.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

# --- what we look for -------------------------------------------------------

TARGET_SMALI = "com/android/wallpaper/picker/CategoryFragment$5$1.smali"

RUN_SIGNATURE = ".method public run()V\n    .registers 11\n"
RUN_SIGNATURE_PATCHED = ".method public run()V\n    .registers 12\n"

ANCHOR_CAST = "    check-cast p0, Landroid/view/View;\n"
ANCHOR_NEXT = "    new-instance v2, Lcom/android/wallpaper/picker/CategoryFragment$$ExternalSyntheticLambda2;"

SKIP_LABEL = ":patch_skip"


def fail(msg: str) -> "NoReturn":  # type: ignore[name-defined]
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def run(cmd: list[str], **kw) -> None:
    print("+", " ".join(cmd))
    proc = subprocess.run(cmd, **kw)
    if proc.returncode != 0:
        fail(f"command failed ({proc.returncode}): {' '.join(cmd)}")


def patch_smali(text: str) -> str:
    if SKIP_LABEL in text:
        fail("looks already patched (found :patch_skip)")

    if RUN_SIGNATURE not in text:
        fail(
            "could not find `.method public run()V` with `.registers 11` "
            "in CategoryFragment$5$1 - wrong app version or already modified?"
        )
    text = text.replace(RUN_SIGNATURE, RUN_SIGNATURE_PATCHED)

    cast_at = text.find(ANCHOR_CAST)
    if cast_at == -1:
        fail("could not locate the unchecked `check-cast p0, Landroid/view/View;`")
    if text.find(ANCHOR_CAST, cast_at + 1) != -1:
        fail("more than one matching cast in that method - refusing to guess")
    if ANCHOR_NEXT not in text[cast_at:]:
        fail("cast anchor found but it is not the one we expect (no Lambda2 after it)")

    guarded = (
        "    instance-of v10, p0, Landroid/view/View;\n"
        "\n"
        f"    if-eqz v10, {SKIP_LABEL}\n"
        "\n"
        "    check-cast p0, Landroid/view/View;\n"
    )
    text = text[:cast_at] + guarded + text[cast_at + len(ANCHOR_CAST):]

    # Put our label right before the final `return-void` of the patched method.
    end = text.find("\n.end method", cast_at)
    if end == -1:
        fail("could not find end of run() method")
    last_return = text.rfind("    return-void", cast_at, end)
    if last_return == -1:
        fail("could not find the return-void of run()")
    text = text[:last_return] + f"    {SKIP_LABEL}\n" + text[last_return:]

    return text


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("apk", type=Path, help="original Google Wallpapers 12-7813233 APK")
    ap.add_argument("-o", "--output", type=Path, default=Path("base-patched.apk"))
    ap.add_argument("--baksmali", type=Path, required=True, help="baksmali.jar")
    ap.add_argument("--smali", type=Path, required=True, help="smali.jar")
    ap.add_argument("--signer", type=Path, help="uber-apk-signer.jar (optional)")
    ap.add_argument("--java", default="java")
    args = ap.parse_args()

    if not args.apk.is_file():
        fail(f"no such APK: {args.apk}")
    for jar in (args.baksmali, args.smali):
        if not jar.is_file():
            fail(f"missing jar: {jar}")

    work = Path(tempfile.mkdtemp(prefix="wp-patch-"))
    try:
        # 1. pull classes.dex out of the APK
        with zipfile.ZipFile(args.apk) as zf:
            names = zf.namelist()
            if "classes.dex" not in names:
                fail("APK has no classes.dex")
            dex = zf.read("classes.dex")
        (work / "classes.dex").write_bytes(dex)

        # 2. baksmali
        smali_dir = work / "smali"
        run([args.java, "-jar", str(args.baksmali), "d", str(work / "classes.dex"), "-o", str(smali_dir)])

        target = smali_dir / TARGET_SMALI
        if not target.is_file():
            fail(f"missing {TARGET_SMALI} - not the expected app version")

        original = target.read_text(encoding="utf-8")
        target.write_text(patch_smali(original), encoding="utf-8")
        print(f"patched {TARGET_SMALI}")

        # 3. smali back to dex
        new_dex = work / "classes-patched.dex"
        run([args.java, "-jar", str(args.smali), "a", str(smali_dir), "-o", str(new_dex)])

        # 4. repack: rebuild the zip so `classes.dex` is really replaced
        #    (zipfile append would create a duplicate entry instead)
        repacked = work / "repacked.apk"

        def is_signature_entry(name: str) -> bool:
            upper = name.upper()
            return (
                upper.startswith("META-INF/")
                and (upper.endswith((".RSA", ".DSA", ".EC", ".SF")) or upper == "META-INF/MANIFEST.MF")
            )

        with zipfile.ZipFile(args.apk) as src, zipfile.ZipFile(repacked, "w") as dst:
            for info in src.infolist():
                if info.filename == "classes.dex" or is_signature_entry(info.filename):
                    continue
                # keep per-entry storage method (resources.arsc must stay STORED)
                dst.writestr(info, src.read(info.filename))
            dst.writestr("classes.dex", new_dex.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)

        # 5. sign
        if args.signer:
            out_dir = work / "signed"
            run([args.java, "-jar", str(args.signer), "-a", str(repacked), "-o", str(out_dir)])
            produced = sorted(out_dir.glob("*Signed.apk"))
            if not produced:
                fail("signer produced no output")
            shutil.move(str(produced[-1]), args.output)
        else:
            fail("pass --signer (e.g. uber-apk-signer.jar) so the APK gets a v1+v2+v3 signature")

        print()
        print(f"done -> {args.output}")
        print("next:")
        print("  adb shell pm uninstall com.google.android.apps.wallpaper")
        print(f"  adb install '{args.output}'")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
