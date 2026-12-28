# -*- coding: utf-8 -*-
"""Build per-locale index.html from _template.html + _strings.py + assets.

en -> root index.html ; every other locale -> {subdir}/index.html.
Copies per-locale screenshots (block / payoff) into assets/{lang}/ and builds a
responsive YouTube embed (16:9 landscape on desktop, 9:16 Short on phones, chosen
client-side). Also writes sitemap.xml.

Usage: python _build.py
"""
import sys, io, re, shutil, html
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).parent

# (lang_key in STRINGS, subdir, hreflang) — subdir "" == root (en)
LOCALES = [
    ("en", "", "en"), ("ja", "ja", "ja"), ("ko", "ko", "ko"),
    ("zh-CN", "zh-CN", "zh-CN"), ("zh-TW", "zh-TW", "zh-TW"),
    ("es", "es", "es"), ("pt", "pt-BR", "pt-BR"), ("fr", "fr", "fr"),
    ("de", "de", "de"), ("ru", "ru", "ru"), ("ar", "ar", "ar"), ("hi", "hi", "hi"),
]
LANG_NAMES = {
    "en": "English", "ja": "日本語", "ko": "한국어", "zh-CN": "简体中文",
    "zh-TW": "繁體中文", "es": "Español", "pt-BR": "Português (BR)",
    "fr": "Français", "de": "Deutsch", "ru": "Русский", "ar": "العربية", "hi": "हिन्दी",
}
BASE_URL = "https://sakuradevjp.github.io/nagikeep-notes"

# store_screenshots/_store/<dir> name per lp key (zh-CN uses 'zh', pt uses 'pt')
STORE_DIR = {"en": "en", "ja": "ja", "ko": "ko", "zh-CN": "zh", "zh-TW": "zh-TW",
             "es": "es", "pt": "pt", "fr": "fr", "de": "de", "ru": "ru", "ar": "ar", "hi": "hi"}

# PV video ids (unlisted but embeddable). ja -> Japanese cut, others -> English cut.
V_LAND = {"ja": "VK0WN03jJrg"}; V_LAND_DEF = "7N93wjS98S0"   # horizontal 16:9
V_PORT = {"ja": "wv0JJvPOTWQ"}; V_PORT_DEF = "10ioyKgSXPo"   # vertical 9:16
ALLOW = ("accelerometer; autoplay; clipboard-write; encrypted-media; "
         "gyroscope; picture-in-picture; web-share")


def url_for(subdir): return f"{BASE_URL}/" if subdir == "" else f"{BASE_URL}/{subdir}/"


def play_url(hreflang):
    # The referrer lets NagiKeep's Console attribute installs to the LP and its language page;
    # it carries no user or device data. "&" is escaped because this lands in an href.
    referrer = f"utm_source%3Dnagikeep_lp%26utm_medium%3Dweb%26utm_campaign%3D{hreflang}"
    return f"https://play.google.com/store/apps/details?id=jp.sakuradev.notikeep&amp;referrer={referrer}"


def hreflang_block():
    lines = [f'<link rel="alternate" hreflang="{hl}" href="{url_for(sd)}">' for _, sd, hl in LOCALES]
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{BASE_URL}/">')
    return "\n".join(lines)


def lang_switcher(current_subdir):
    parts = []
    for _, sd, hl in LOCALES:
        name = LANG_NAMES[hl]
        parts.append(f'<strong>{name}</strong>' if sd == current_subdir else f'<a href="{url_for(sd)}">{name}</a>')
    return ' · '.join(parts)


def video_html(lp_key, heading, title):
    land = V_LAND.get(lp_key, V_LAND_DEF)
    port = V_PORT.get(lp_key, V_PORT_DEF)
    h, t = html.escape(heading), html.escape(title)
    return (
        '<section class="video"><div class="wrap">\n'
        f'  <div class="center"><h2>{h}</h2></div>\n'
        f'  <div class="video-embed" data-land="{land}" data-port="{port}" data-title="{t}">\n'
        f'    <noscript><iframe src="https://www.youtube.com/embed/{land}?rel=0" title="{t}"'
        f' allow="{ALLOW}" allowfullscreen></iframe></noscript>\n'
        '  </div>\n</div></section>'
    )


def copy_assets(lp_key):
    src = ROOT.parent / "notikeep" / "store_screenshots" / "_store" / STORE_DIR.get(lp_key, lp_key)
    dst = ROOT / "assets" / lp_key
    dst.mkdir(parents=True, exist_ok=True)
    for src_name, dst_name in (("2_block.png", "block.png"), ("2b_payoff.png", "payoff.png")):
        s = src / src_name
        if s.exists():
            shutil.copy2(s, dst / dst_name)
        else:
            print(f"  ! {lp_key}: missing asset {src_name}")


def build():
    from _strings import STRINGS
    template = (ROOT / "_template.html").read_text(encoding="utf-8")
    for lang_key, subdir, hreflang in LOCALES:
        if lang_key not in STRINGS:
            print(f"WARN: no strings for {lang_key}, skipping"); continue
        copy_assets(lang_key)
        s = dict(STRINGS[lang_key])
        s["LANG_ATTR"] = hreflang
        s["DIR_ATTR"] = ' dir="rtl"' if hreflang == "ar" else ""
        s["HREFLANG_LINKS"] = hreflang_block()
        s["LANG_SWITCHER"] = lang_switcher(subdir)
        s["CANONICAL_URL"] = url_for(subdir)
        s["PLAY_URL"] = play_url(hreflang)
        # Commerce-law notice: same app, so it shares the page in notikeep-notes. Japanese only.
        s["LEGAL_LINK"] = (
            '\n    <p style="font-size:12px"><a href="https://sakuradevjp.github.io/notikeep-notes/ja/legal/">'
            '特定商取引法に基づく表記</a></p>'
            if hreflang == "ja" else ""
        )
        s["ASSET_BASE"] = f"assets/{lang_key}/" if subdir == "" else f"../assets/{lang_key}/"
        s["VIDEO_HTML"] = video_html(lang_key, s.get("VIDEO_H2", "See it in action"), s.get("TITLE", ""))
        out = template
        for k, v in s.items():
            out = out.replace(f"{{{{{k}}}}}", v)
        leftover = set(re.findall(r"\{\{[A-Z0-9_]+\}\}", out))
        if leftover:
            print(f"  ! {lang_key}: unsubstituted {leftover}")
        target = ROOT / "index.html" if subdir == "" else ROOT / subdir / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(out, encoding="utf-8")
        print(f"  wrote {target.relative_to(ROOT)} ({len(out)} chars)")
    write_sitemap()


def write_sitemap():
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
             '        xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for _, subdir, _ in LOCALES:
        lines += ["  <url>", f"    <loc>{url_for(subdir)}</loc>", "    <changefreq>monthly</changefreq>",
                  f"    <priority>{'1.0' if subdir == '' else '0.8'}</priority>"]
        for _, sd2, hl2 in LOCALES:
            lines.append(f'    <xhtml:link rel="alternate" hreflang="{hl2}" href="{url_for(sd2)}"/>')
        lines.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}/"/>')
        lines.append("  </url>")
    lines.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  wrote sitemap.xml ({len(LOCALES)} URLs)")


if __name__ == "__main__":
    build()
