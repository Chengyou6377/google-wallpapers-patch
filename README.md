# 在非 Pixel 的 AOSP / 定制 Android 上跑起 Google 壁纸

**语言：中文（本页） · [English](README.en.md)**

> ### ⚠️ 本仓库由 AI 生成
>
> **这里所有文件都是 AI 编码代理写的**，在一次交互式排障过程中完成，由人类操作者指挥。
> 人类提供了设备、现象、截图，并全程用"这样不行，再试"来纠偏；代理负责撰写文档、脚本与分析。
>
> **本中文版已经由人类操作者审阅过。** 英文版 [README.en.md](README.en.md) 则没有——操作者不读英文，
> 那份文本是代理直接写就、未经人类核对的，措辞与表述请自行斟酌。
> 两版若有出入，**以本中文版为准**。
>
> 使用 `patch/apply_patch.py` 前请自己读一遍。它会在你的机器上改动 APK 并重新签名。
> 如果你觉得哪里不对，那大概真的不对。

> **范围说明：** 本仓库的所有工作都是在 **Android 12** 上、针对 Google 壁纸 `12-7813233`
> 实际完成的。涉及的机制本身不绑定版本，所以思路可以往更高的 Android 版本迁移
> ——见[关于其他更高的 Android 版本](#关于其他更高的-android-版本)——但偏移量、类名和版本号会变。


把 **Pixel 系统镜像版**的 Google 壁纸（`12-7813233`）在 OEM Android 12 设备上跑通，
分类、壁纸网格、预览、**设置壁纸**全都能用。

实践设备：**海贝 R4** 播放器（Android 12 / SDK 31，`HiBy/R4/R4:12/SKQ1.211006.001`），
比 Pixel 离得不能再远的一台机器。

> **本仓库不附带任何谷歌二进制文件。** 这里是文档 + 一个脚本，脚本在**你自己的机器上**
> 给你**自己**的 APK 打补丁。见[法律](#法律)。

---

## 适用场景

**适用于把 `com.google.android.apps.wallpaper` 或 `com.android.wallpaper` 删除掉的
AOSP 或修改版 Android。**

前者是谷歌的壁纸选择器，后者是 AOSP 自带的壁纸选择器。ROM 作者把它们删掉之后，
系统里就**只剩图库可以选择壁纸了**：无法设定锁屏与主屏幕使用不同的壁纸；莫奈取色（动态取色）
的配色也改不了（Android 13 及以上才有）。

本仓库就是把那个 App 装回这类机器，并让它真的能用。

有两个前提必须先讲清楚：

- **它不会把系统集成一起补回来。** 这个 App 本身没有桌面图标，得靠 `adb` 或快捷方式工具启动
  （见[启动](#4-启动)）。厂商的入口——设置里的「壁纸」、桌面长按——可能仍然指向厂商自己的选择器，
  本补丁不改变这一点。
- **framework 的 API 本身必须还在。** 它只在 framework 相对完整的 Android 12 上有效
  （海贝 R4 属于这种）。如果 API 本身就被砍了，它救不了——比如 Android 16 上的 MIUI，
  App 能装上但完全不可用。

如果你用的是 Pixel，或设备本来就有可用的「壁纸和样式」，那这套东西你不需要。

---

## 一句话总结

三件事各自独立，**只修一件都不够**，任何一件没解决，壁纸选择器都会“能打开但什么都看不到”：

| # | 问题 | 解决办法 |
|---|---|---|
| 1 | 分类页崩溃 `ClassCastException: ViewRootImpl cannot be cast to View` | [`patch/apply_patch.py`](patch/apply_patch.py) |
| 2 | `ScreenDecorationsUtils.getWindowCornerRadius` 被 hidden API 黑名单拦截 | `settings put global hidden_api_policy 1` |
| 3 | 分类永远为空，**因为启动方式用错了** | 用 `SET_WALLPAPER` 启动，**不要**用 `g.co/wallpaper` deep link |

第 3 条花了最多时间，而且完全是自找的，网上也没人写。详见下文。

---

## 为什么不能直接去 Play 商店装

Play 商店上这个包的版本**最高只到 `10-6793674`**（versionCode `200000010`，2020 年那套旧界面）。
大家想要的「壁纸和样式」新界面是 **`12-7813233`**（versionCode `200000201`），
它是以 **Pixel 系统镜像内置应用**的形式分发的，不走 Play。

这里有个很坑的地方：因为 `200000201 > 200000010`，Play 会认为你侧载的 v12 **比它自己的还新**，
于是只显示「卸载」，永远不显示「更新」。所以「去 Play 更新一下就能拿到新界面」这件事根本不成立。

版本对照（逐页核实于 APKMirror）：

| 版本 | 渠道 | minSdk | 可用签名 |
|---|---|---|---|
| `10-6793674` | Play 商店 | 29 | `f4a4` **和** `c0bf` |
| `12-7813233` | Pixel 系统镜像 | 31 | `f4a4`（没找到 `c0bf` 版） |
| `14-…`（索尼等） | OEM 预装 | 34 | `f4a4` |

签名 `f4a4` = `SHA-1 f4a4a9d05423b1b691f5aab612d5cec91ae65389`（`CN=wallpaper_picker`）。
`c0bf` **并不是 v10 专属**——更高版本的软件里也找得到带该签名的安装包。
只是 `12-7813233` 这一版当时没有找到（它似乎只发了 `f4a4`），
所以「去找 v12 的 c0bf 版」这条思路在当时没能走通，但并不代表这种签名本身只存在于 v10。

---

## 实测环境

以下所有结论都只在**一台设备**上验证过。换设备很可能不一样。

**验证可用的设备**

| | |
|---|---|
| 设备 | 海贝 R4 音乐播放器（是音乐播放器，不是手机） |
| 构建指纹 | `HiBy/R4/R4:12/SKQ1.211006.001/eng.HiBy.20261111.122516:user/dev-keys` |
| Android | 12 (SDK 31)，`ro.build.type=user`，`ro.debuggable=0` |
| 屏幕 | 750×1334，密度 320（override 272） |
| 启动器 | `com.android.launcher3`（Quickstep） |
| 被测应用 | Google 壁纸 `12-7813233`，versionCode `200000201`，签名 `f4a4` |
| 结果 | 分类、壁纸网格、预览、设置壁纸全部可用，零崩溃 |

**另外查过的设备（仅供参考）**

| 设备 | Android | 说明 |
|---|---|---|
| 索尼 NW-A300 音乐播放器（随身听） | 14 (SDK 34) | 也内置同名 `com.google.android.apps.wallpaper`，**是索尼系统自带的应用**（预装在 `/system_ext/priv-app/Wallpaper`），版本 `14-11504307`，**minSdk 34**，装不进 Android 12，只能当参考。同签名 `f4a4`、同样是 Pixel 衍生代码，同样缺 `com.google.android.apps.wallpaper.nexus`。 |
| 小米 14 | 16 (SDK 36) | 装的是 **`16`**（versionCode `200000300`，minSdk/targetSdk 36，经 `com.miui.packageinstaller` 安装），不是 v12。启动即崩：`NoSuchMethodError: No direct method <init>()V in class Landroid/view/DisplayInfo;`，崩在 `DisplayUtils.getRealSize` → `isLargeScreenDevice` → `CustomizationPickerActivity.onCreate`。当时没在那台机器上试过 `hidden_api_policy`，所以未继续排查。 |

**完全没测过**：Pixel 设备（它们不需要这些）、AOSP / GrapheneOS 类 ROM、
Android 13 / 15 的 OEM 设备、平板、折叠屏。
如果补丁或 `SET_WALLPAPER` 入口在你机器上表现不同，带上你的 `ro.build.fingerprint` 提个 issue 会很有帮助。

---

## 三个坑

### 坑 1：没有保护的强转

```
java.lang.ClassCastException: android.view.ViewRootImpl cannot be cast to android.view.View
    at com.android.wallpaper.picker.CategoryFragment$5$1.run(SourceFile:41)
```

`run()` 拿到壁纸预览的 `ImageView`，往上找父容器挂点击监听：

```smali
invoke-virtual {p0}, Landroid/widget/ImageView;->getParent()Landroid/view/ViewParent;
move-result-object p0
check-cast p0, Landroid/view/View;          # ← 死在这
```

Pixel 上父容器是 `FrameLayout`；而很多 OEM ROM 里这个预览视图会变成窗口根视图，
`getParent()` 返回 `ViewRootImpl`，它**不是** `View`，于是应用还没画出来就崩了。

### 坑 2：hidden API 黑名单

```
W .apps.wallpape: Accessing hidden method
  Lcom/android/internal/policy/ScreenDecorationsUtils;->getWindowCornerRadius(Landroid/content/res/Resources;)F
  (blocked, linking, denied)
E AndroidRuntime: java.lang.NoSuchMethodError: No static method getWindowCornerRadius(...)
```

**方法本身是在的**，只是被 hidden API 策略挡了，解释器把它变成了 `NoSuchMethodError`。
所以：看到 `NoSuchMethodError` 别急着去反编译 `framework.jar`，
先在 logcat 里搜 `(blocked, linking, denied)`，十秒钟的事，能省一天。

```bash
adb shell settings put global hidden_api_policy 1
```

这是全局开发者开关。v10（targetSdk 29）不需要，只有 v12 需要。

### 坑 3：deep link 会让分类永远为空

`CategorySelectorFragment.onCreateView()`：

```java
if (!isDeepLink(getActivity().getIntent())) {
    host.fetchCategories();          // ← 带 URL 的 intent 直接跳过
}
```

于是用这条看起来最顺手的命令启动：

```bash
# ✗ 错的：分类永远是空的
adb shell am start -a android.intent.action.VIEW -d 'https://g.co/wallpaper' \
  -n com.google.android.apps.wallpaper/com.android.wallpaper.picker.DeepLinkActivity
```

`isDeepLink()` 返回 true，`fetchCategories()` 完全不被调用，`onCategoryReceived()` 一次都不触发，
分类网格永远空白，**而且 logcat 里一个错误都没有**。
与此同时当前壁纸预览、应用网格那些都正常，所以看起来特别像"数据源有问题"，
而不像"启动参数有问题"。

换成正常入口就好：

```bash
# ✓ 对的
adb shell am start -a android.intent.action.SET_WALLPAPER \
  -n com.google.android.apps.wallpaper/com.android.customization.picker.CustomizationPickerActivity
```

再点「更换壁纸」。

---

## 怎么用

### 0. 自己准备 APK

从 APKMirror 下 `12-7813233`（versionCode `200000201`，签名 `f4a4`），或从 Pixel 镜像里取。
**本仓库不含 APK。**

### 1. 打补丁

需要 Java 和三个 jar：

- [`baksmali.jar` / `smali.jar`](https://github.com/baksmali/smali/releases)（测过 v2.5.x）
- [`uber-apk-signer.jar`](https://github.com/patrickfav/uber-apk-signer/releases)（测过 v1.3.0）

```bash
python3 patch/apply_patch.py base.apk -o base-patched.apk \
    --baksmali baksmali.jar --smali smali.jar --signer uber-apk-signer.jar
```

产物会做 zipalign 并打 **v1+v2+v3** 签名（debug key）。
因为签名变了，装之前**必须先卸载原版**：

```bash
adb shell pm uninstall com.google.android.apps.wallpaper
adb install base-patched.apk
```

> 副作用：这个包不再是谷歌签名，Play 商店从此无法更新它。原版留个备份。

### 2. 放开 hidden API

```bash
adb shell settings put global hidden_api_policy 1
```

### 3. （可选）装 Pixel / OEM 壁纸合集

不装也能用，但分类只有本地的三个：**我的照片 / 设备上的壁纸 / 动态壁纸**。

想要 Pixel 1 … Pixel 10、Fold 和各种 OEM 合集，需要装一个提供资源包
`com.google.android.apps.wallpaper.nexus` 的 stub：

<https://github.com/osmanonurkoc/OEM_Wallpaper_Images/releases>

那个 APK 有 ~893 MB，因为把 JPEG 原图全打包进去了。它是**纯资源包**
（`android:hasCode="false"`、零权限），相对安全，但很大且是第三方，自行权衡。

> 这些 stub 壁纸**无法改成网络获取**。它们是 `SystemStaticWallpaperInfo`，
> 通过 `getIdentifier(id, "drawable", pkg)` 解析，必须是 APK 内的 drawable 资源，
> 没有任何 URL 下载路径。App 里唯一走网络的是 Backdrop（「地球」那类），
> 来自 `clients3.google.com`，但它依赖 Pixel 设备标签（`com.google.android.feature.PIXEL_EXPERIENCE` 等），
> 普通设备拿不到。

### 4. 启动

```bash
adb shell am start -a android.intent.action.SET_WALLPAPER \
  -n com.google.android.apps.wallpaper/com.android.customization.picker.CustomizationPickerActivity
```

**更日常的打开方式**：在系统「设置 → 壁纸」里点「**壁纸与个性化**」，即可进入该界面
（类原生 Android 上这条路径通常可用；厂商把自己的入口改掉的 ROM 上可能不会再指向它）。

这个 App **本身没有桌面图标**（只有 `MAIN`，没有 `LAUNCHER` 分类），
所以在入口被厂商改掉的机器上，还是得用上面的命令，或者用 `Activity Launcher` 之类的工具指向
`com.android.customization.picker.CustomizationPickerActivity`。

---

## 实测可用的部分

海贝 R4（Android 12）上验证，零崩溃，`system_server` 无事：

- 「壁纸和样式」主界面：当前锁屏/主屏预览、应用网格
- 更换壁纸 → 分类网格
- 分类 → 壁纸网格
- 壁纸 → 预览页 → **设置壁纸**

| 入口 | 结果 |
|---|---|
| `com.android.customization.picker.CustomizationPickerActivity` + `SET_WALLPAPER` | ✅ 推荐 |
| `.picker.CategoryPickerActivity`（MAIN，无图标） | ✅ 打补丁后可用，显示当前壁纸轮播 |
| `DeepLinkActivity` + `g.co/wallpaper` | ⚠️ 能开，但分类永远为空 |

---

## 补丁内容

只改一条分支指令。`CategoryFragment$5$1.run()` 抬高寄存器并加类型守卫：

```diff
 .method public run()V
-    .registers 11
+    .registers 12      # 腾出 v10 作临时寄存器（p0 变成 v11）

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

行为变化：父容器不是 `View` 时，只是**不挂那个点击监听**——失去"点预览图进选择器"，
但「更换壁纸」按钮照常工作，且不再崩溃。

`patch/apply_patch.py` 只做这件事，锚点匹配不上（版本不对 / 已打过补丁）会直接报错退出。

---

## 回退

```bash
adb shell pm uninstall com.google.android.apps.wallpaper
adb install <你原来的 v12.apk>

# 或者干脆回 Play 版
adb shell settings put global hidden_api_policy null
# 再从 Play 安装
```

---

## 关于其他更高的 Android 版本

本仓库只在 Android 12 上实际做过，但**更高版本的 Android 很可能会遇到同一类问题**：
hidden API 被拦、没做保护的强转、以及 deep link 会静默跳过分类加载——这三样都不是
Android 12 独有的机制。

所以如果你在 Android 13 / 14 / 15 / 16 上遇到壁纸选择器缺失、打开后空白或崩溃，
**这个仓库大概仍然可以作为修改思路参考**：具体的 smali 位置、类名和版本号会变，
但排查的顺序和改法是可以照搬的。

---

## 法律

- Google 壁纸是 Google LLC 的专有软件。本仓库**不含**任何谷歌代码、APK 或提取出的资源，
  只有脚本和文字。
- 脚本只在**你自己的机器上**修改 APK 副本，用于你自己的设备。这是否合法请按你所在地判断。
- **不要分发打过补丁的 APK**。那是明确的侵权，也会让账号被封。
- 可选的 `OEM_Wallpaper_Images` stub 是 [@osmanonurkoc](https://github.com/osmanonurkoc) 的第三方项目，
  作者以 GPL 授权，壁纸美术版权归各自权利人。**请给链接，不要镜像。**
- 与 Google / Sony / HiBy 均无关联。

## 许可

本仓库内容（脚本 + 文档）以 MIT 协议发布，见 [LICENSE](LICENSE)。
