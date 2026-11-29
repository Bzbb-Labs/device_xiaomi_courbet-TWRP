#!/usr/bin/env python3
"""Apply build-time CI patches to the synced OrangeFox source tree."""

import pathlib
import sys


def replace_unique(
    path: pathlib.Path,
    anchor: str,
    replacement: str,
    marker: str,
    *,
    expected_count: int = 1,
    optional: bool = False,
) -> None:
    if not path.is_file():
        if optional:
            print(f"WARN: {path} not found; skipping optional patch")
            return
        print(f"ERROR: {path} not found", file=sys.stderr)
        sys.exit(1)

    src = path.read_text(encoding="utf-8")
    if marker in src:
        print(f"Already patched: {path} ({marker[:48]}...)")
        return

    count = src.count(anchor)
    if count != expected_count:
        if optional:
            print(f"WARN: expected {expected_count} anchor(s) in {path}, found {count}; skipping")
            return
        print(
            f"ERROR: expected {expected_count} anchor(s) in {path}, found {count}:\n{anchor}",
            file=sys.stderr,
        )
        sys.exit(1)

    path.write_text(src.replace(anchor, replacement), encoding="utf-8")
    print(f"Patched {path} ({count} replacement(s))")


def patch_soong(build_dir: pathlib.Path) -> None:
    anchor = "\tinvocationEnv := make(map[string]string)\n"
    patch = (
        anchor
        + '\tfor _, k := range []string{"GOMEMLIMIT", "GOGC", "GOMAXPROCS"} {\n'
        + '\t\tif v := os.Getenv(k); v != "" {\n'
        + "\t\t\tinvocationEnv[k] = v\n"
        + "\t\t}\n"
        + "\t}\n"
    )
    replace_unique(
        build_dir / "build/soong/ui/build/soong.go",
        anchor,
        patch,
        "GOMEMLIMIT",
        optional=True,
    )


def patch_recovery(build_dir: pathlib.Path) -> None:
    rec = build_dir / "bootable/recovery"

    # 1. Custom console banner in TWFunc::Welcome_Message()
    replace_unique(
        rec / "twrp-functions.cpp",
        '    gui_print("--------------------------\\n");\n    Fox_Has_Welcomed++;\n',
        '    gui_print("\\n");\n'
        '    gui_print_color("green", "Powered by Bzbb.\\n");\n'
        '    gui_print("--------------------------\\n");\n'
        '    Fox_Has_Welcomed++;\n',
        'Powered by Bzbb.',
    )

    # 2. Omit the [Branch] line from the welcome banner
    replace_unique(
        rec / "twrp-functions.cpp",
        '    gui_print("[Branch]    : %s\\n", OF_CURRENT_BRANCH);\n',
        '    // [Branch] line omitted\n',
        '// [Branch] line omitted',
    )

    # 3. Drop support-line chatter, keep [Build type]
    replace_unique(
        rec / "twrp-functions.cpp",
        '    if (uppercase(FOX_BUILD) == "UNOFFICIAL")\n'
        '      \tgui_msg(Msg(msg::kWarning, "fox_build_type_unofficial=[Build type]: Unofficial. No official support for unofficial builds"));\n'
        '    else {\n'
        '    \tgui_msg(Msg("fox_build_type=[Build type]: {1}")(FOX_BUILD_TYPE));\n'
        '    \tif (uppercase(FOX_BUILD_TYPE) == "BETA" || uppercase(FOX_BUILD_TYPE) == "STABLE") {\n'
        '    \t    string tg_link = "https://t.me/OrangeFoxChat";\n'
        '    \t    gui_msg(Msg("fox_support=[Support]   : {1}")(tg_link.c_str()));\n'
        '    \t} else {\n'
        '    \t    gui_msg(Msg(msg::kWarning, "fox_nosupport=[Support]   : No official support for unknown builds"));\n'
        '    \t}\n'
        '    }\n',
        '    // [Support] line omitted\n'
        '    gui_msg(Msg("fox_build_type=[Build type]: {1}")(FOX_BUILD_TYPE));\n',
        '// [Support] line omitted',
    )

    # 4. Skip virtual A/B snapshot creation & check at startup
    replace_unique(
        rec / "twrp-functions.cpp",
        '  TWFunc::Welcome_Message();\n',
        '  TWFunc::Welcome_Message();\n'
        '  TWFunc::Fox_Property_Set("ro.virtual_ab.skip_snapshot_check", "true");\n'
        '  TWFunc::Fox_Property_Set("ro.virtual_ab.skip_snapshot_creation", "true");\n',
        'ro.virtual_ab.skip_snapshot_creation',
    )

    # 5. Install custom maintainer avatar in Settings -> About
    avatar_src = pathlib.Path(__file__).resolve().parent / "maintainer.png"
    avatar_dst = rec / "gui/theme/portrait_hdpi/images/Default/About/maintainer.png"
    if not avatar_src.is_file():
        print(f"WARN: {avatar_src} not found; add maintainer.png to install the avatar")
    elif not avatar_dst.parent.is_dir():
        print(f"ERROR: {avatar_dst.parent} not found", file=sys.stderr)
        sys.exit(1)
    else:
        avatar_bytes = avatar_src.read_bytes()
        if avatar_dst.is_file() and avatar_dst.read_bytes() == avatar_bytes:
            print(f"Already installed: {avatar_dst}")
        else:
            avatar_dst.write_bytes(avatar_bytes)
            print(f"Installed maintainer avatar: {avatar_dst}")

    # 6. Set the OF dark theme (Dark) as the default UI style
    dark_src = rec / "gui/theme/portrait_hdpi/themes/styles/Dark.xml"
    style_dst = rec / "gui/theme/portrait_hdpi/themes/style.xml"
    if not dark_src.is_file():
        print(f"ERROR: {dark_src} not found", file=sys.stderr)
        sys.exit(1)
    dark_bytes = dark_src.read_bytes()
    if style_dst.is_file() and style_dst.read_bytes() == dark_bytes:
        print(f"Already installed: {style_dst}")
    else:
        style_dst.write_bytes(dark_bytes)
        print(f"Installed default dark theme: {style_dst}")


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <BUILD_DIR>", file=sys.stderr)
        sys.exit(2)

    build_dir = pathlib.Path(sys.argv[1]).resolve()
    patch_soong(build_dir)
    patch_recovery(build_dir)


if __name__ == "__main__":
    main()
