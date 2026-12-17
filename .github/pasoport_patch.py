# -*- coding: utf-8 -*-
# pasoport_patch.py - Pasoport 独自パッチ（RDGen の Windows / macOS ビルド共通）
# 置き場所: 自分の rdgen リポジトリの .github/pasoport_patch.py
# ここを書き換えると、次のビルドから Windows 版・Mac 版の両方に反映されます。

# ===== 設定（ここだけ変えればOK）=====
ID_SIZE      = 30                               # ID の文字サイズ（標準 22）
PW_SIZE      = 34                               # パスワードの文字サイズ（標準 15）
SLOGAN_JA    = "We'll be alright"                # 「RustDesk について」の一文（日本語 Windows/Mac）
SLOGAN_EN    = "Pasoport - PC support service"  # 同（日本語以外）
OWNER        = "Team remote support"            # Copyright の名前
LOGO_MAX_W   = 360                              # ロゴの最大幅（標準 300）
LOGO_MAX_H   = 100                              # ロゴの最大高さ（標準 60）
RUN_ELEVATED = False                             # 起動時に管理者権限を求める（管理者ユーザーなら UAC で「はい」→最初から管理者で動作）
# =====================================

import re, glob

def patch_font():
    p = "flutter/lib/desktop/pages/desktop_home_page.dart"
    s = open(p, encoding="utf-8").read()
    s, n1 = re.subn(
        r"(controller: model\.serverId,[\s\S]*?style: TextStyle\(\s*)fontSize: 22,(\s*)(?:color: MyTheme\.idColor,\s*)?",
        r"\g<1>fontSize: %d,\g<2>color: Theme.of(context).brightness == Brightness.dark ? Colors.white : MyTheme.idColor,\g<2>" % ID_SIZE,
        s, count=1)
    s, n2 = re.subn(r"style: TextStyle\(fontSize: 15\),", "style: TextStyle(fontSize: %d, fontWeight: FontWeight.bold)," % PW_SIZE, s, count=1)
    open(p, "w", encoding="utf-8").write(s)
    return "ID %d / password %d" % (n1, n2)

def patch_9digit_id():
    p = "libs/hbb_common/src/config.rs"
    s = open(p, encoding="utf-8").read()
    old = "id &= 0x1FFFFFFF;"
    n = s.count(old)
    s = s.replace(old, "id &= 0x1FFFFFFF;\n                id += 100_000_000; // pasoport: always 9 digits", 1)
    open(p, "w", encoding="utf-8").write(s)
    return n
def patch_restart_relaunch():
    # 1) portable launcher: remember where the downloaded exe is
    p = "libs/portable/src/main.rs"
    s = open(p, encoding="utf-8").read()
    a = "    ) {\n        if click_setup {"
    b = ("    ) {\n"
         "        if let (Ok(me), Some(d)) = (std::env::current_exe(), exe.parent()) {\n"
         "            let _ = std::fs::write(d.join(\"pasoport_launcher.txt\"), me.to_string_lossy().as_bytes());\n"
         "        }\n"
         "        if click_setup {")
    n1 = s.count(a)
    s = s.replace(a, b, 1)
    open(p, "w", encoding="utf-8").write(s)
    # 2) before a remote restart: register the downloaded exe in RunOnce (portable only)
    p = "src/server/connection.rs"
    s = open(p, encoding="utf-8").read()
    a = "                        if self.restart {\n"
    b = a + (
      "                            #[cfg(windows)]\n"
      "                            {\n"
      "                                use std::os::windows::process::CommandExt;\n"
      "                                if let Ok(me) = std::env::current_exe() {\n"
      "                                    if let Some(d) = me.parent() {\n"
      "                                        if let Ok(l) = std::fs::read_to_string(d.join(\"pasoport_launcher.txt\")) {\n"
      "                                            let l = l.trim().to_string();\n"
      "                                            if !l.is_empty() && std::path::Path::new(&l).exists() {\n"
      "                                                let v = format!(\"\\\"{}\\\"\", l);\n"
      "                                                let r = std::process::Command::new(\"reg\")\n"
      "                                                    .args([\"add\", r\"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\RunOnce\", \"/v\", \"PasoportSupport\", \"/t\", \"REG_SZ\", \"/d\", v.as_str(), \"/f\"])\n"
      "                                                    .creation_flags(0x08000000)\n"
      "                                                    .output();\n"
      "                                                log::info!(\"pasoport RunOnce registered: {:?}\", r.map(|o| o.status));\n"
      "                                            }\n"
      "                                        }\n"
      "                                    }\n"
      "                                }\n"
      "                            }\n")
    n2 = s.count(a)
    s = s.replace(a, b, 1)
    open(p, "w", encoding="utf-8").write(s)
    return "launcher %d / connection %d" % (n1, n2)

def patch_slogan():
    n = 0
    for p in glob.glob("src/lang/*.rs"):
        s = open(p, encoding="utf-8").read()
        text = SLOGAN_JA if p.endswith("ja.rs") else SLOGAN_EN
        s, k = re.subn(r'\("Slogan_tip", "[^"]*"\)', '("Slogan_tip", "' + text + '")', s)
        if k:
            open(p, "w", encoding="utf-8").write(s)
            n += k
    return n

def patch_copyright():
    p = "flutter/lib/desktop/pages/desktop_setting_page.dart"
    s = open(p, encoding="utf-8").read()
    s, n = re.subn(r"(Copyright © \$\{DateTime\.now\(\)\.toString\(\)\.substring\(0, 4\)\} )[^\\']*(\\n\$license)",
                   lambda m: m.group(1) + OWNER + m.group(2), s, count=1)
    open(p, "w", encoding="utf-8").write(s)
    return n

def patch_logo():
    p = "flutter/lib/common.dart"
    s = open(p, encoding="utf-8").read()
    old = "BoxConstraints(maxWidth: 300, maxHeight: 60)"
    n = s.count(old)
    s = s.replace(old, "BoxConstraints(maxWidth: %d, maxHeight: %d)" % (LOGO_MAX_W, LOGO_MAX_H), 1)
    open(p, "w", encoding="utf-8").write(s)
    return n

def patch_run_elevated():
    # Windows: the downloaded exe (portable packer) asks for admin rights at launch.
    # highestAvailable = administrators get the UAC prompt and run elevated,
    # standard users run normally without being blocked.
    if not RUN_ELEVATED:
        return "skipped"
    p = "res/manifest.xml"
    s = open(p, encoding="utf-8").read()
    if "requestedExecutionLevel" in s:
        return "already"
    add = ('  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">\n'
           '    <security>\n'
           '      <requestedPrivileges>\n'
           '        <requestedExecutionLevel level="highestAvailable" uiAccess="false"/>\n'
           '      </requestedPrivileges>\n'
           '    </security>\n'
           '  </trustInfo>\n')
    n = s.count("</assembly>")
    s = s.replace("</assembly>", add + "</assembly>", 1)
    open(p, "w", encoding="utf-8").write(s)
    return n

for f in (patch_font, patch_9digit_id, patch_restart_relaunch, patch_slogan, patch_copyright, patch_logo, patch_run_elevated):
    try:
        print("pasoport", f.__name__, "->", f())
    except Exception as e:
        print("pasoport", f.__name__, "FAILED:", e)
