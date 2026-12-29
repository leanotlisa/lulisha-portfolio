#!/usr/bin/env python3
"""Swap local videos for Vimeo players. Rerun after every InDesign export:

    python3 vimeo-embeds.py

Safe to run more than once. Add a line to VIDEOS for each uploaded video.
"""
import html
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote

# local filename in publication-web-resources/video -> Vimeo link
VIDEOS = {
    "压缩2phaseless.mp4": "https://vimeo.com/1258632743",
    "last_final-compressed.mp4": "https://vimeo.com/1258632675",
    "lisha_lu_whisperbag_final_-compressed.mp4": "https://vimeo.com/1258632676",
    "sound_class_(1)_(1).mp4": "https://vimeo.com/1258632723",
    "ScreenRecording_10-11-2025_23-00-18_1.mov": "https://vimeo.com/1258632710",
    "Screen_Recording_2025-05-31_at_00.08.30.mov": "https://vimeo.com/1258632698",
    "redpandacompress_angel_1.mp4": "https://vimeo.com/1258632693",
    "redpandacompress__RENDEROUT.mp4": "https://vimeo.com/1258632685",
    "christmas.mp4": "https://vimeo.com/1258632674",
    "Bildschirmaufnahme_2025-11-18_um_22.41.55.mov": "https://vimeo.com/1258632673",
}

ROOT = Path(__file__).resolve().parent / "publication-web-resources"
VIDEO_TAG = re.compile(r'<video\b[^>]*\bid="([^"]+)"[^>]*>.*?</video>', re.S)
SRC = re.compile(r'<source\b[^>]*\bsrc="([^"]+)"', re.S)
JS_ANCHOR = "myMedia.currentTime = time;"
JS_PATCH = """if(myMedia.tagName.toLowerCase() == 'iframe') {
/*Vimeo embed: control the player through its postMessage API.*/
var vimeoOrigin = 'https://player.vimeo.com';
myMedia.contentWindow.postMessage(JSON.stringify({method: 'setCurrentTime', value: time}), vimeoOrigin);
myMedia.contentWindow.postMessage(JSON.stringify({method: 'play'}), vimeoOrigin);
return;
}
"""
# Slideshows: stop the Vimeo player when its slide is left.
JS_PAUSE_ANCHOR = "if(tagName == 'video' || tagName == 'audio') {\nif(!(e.paused)) {"
JS_PAUSE_PATCH = """if(tagName == 'iframe' && e.src.indexOf('https://player.vimeo.com/') == 0) {
e.contentWindow.postMessage(JSON.stringify({method: 'pause'}), 'https://player.vimeo.com');
}
"""


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def norm(name):
    return unicodedata.normalize("NFC", name)


def player_url(link, tag):
    m = re.search(r"vimeo\.com/(\d+)(?:/(\w+))?", link)
    if not m:
        raise SystemExit(f"Not a Vimeo video link: {link}")
    params = ["title=0", "byline=0", "portrait=0"]
    if m[2]:  # unlisted videos carry an extra code
        params.insert(0, f"h={m[2]}")
    opening = tag[: tag.index(">")]
    if "autoplay=" in opening:  # browsers only allow autoplay when muted
        params += ["autoplay=1", "muted=1"]
    if "loop=" in opening:
        params.append("loop=1")
    return f"https://player.vimeo.com/video/{m[1]}?" + "&amp;".join(params)


def frame_style(css, video_id):
    """Turn InDesign's scale() into a real size, so the player is not squashed."""
    rule = re.search(r"#" + re.escape(video_id) + r"\s*\{(.*?)\}", css, re.S)
    t = rule and re.search(
        r"(?<![-\w])transform:\s*translate\(([-\d.]+)%,\s*([-\d.]+)%\)\s*rotate\(([-\d.]+)deg\)"
        r"\s*skew\(([-\d.]+)deg\)\s*scale\(([-\d.]+),\s*([-\d.]+)\)", rule[1])
    if not t:
        raise SystemExit(f"No position found in the CSS for {video_id}")
    x, y, rotate, skew, sx, sy = map(float, t.groups())
    if rotate or skew:
        raise SystemExit(f"{video_id} is rotated or skewed; place it by hand.")
    return (f"border:0;position:absolute;transform:none;left:{x:g}%;top:{y:g}%;"
            f"width:{sx * 100:g}%;height:{sy * 100:g}%")


def main():
    videos = {norm(k): v for k, v in VIDEOS.items()}

    js = ROOT / "script" / "idGeneratedScript.js"
    text = read(js)
    if "player.vimeo.com" not in text:
        crlf = "\r\n" in text
        text = text.replace("\r\n", "\n")
        for anchor, patch in ((JS_ANCHOR, JS_PATCH), (JS_PAUSE_ANCHOR, JS_PAUSE_PATCH)):
            if text.count(anchor) != 1:
                raise SystemExit("idGeneratedScript.js has changed; Vimeo patch not applied.")
            text = text.replace(anchor, patch + anchor)
        write(js, text.replace("\n", "\r\n") if crlf else text)
        print("patched PLAY button and slideshow script")

    css = read(ROOT / "css" / "idGeneratedStyles.css")
    for page in sorted((ROOT / "html").glob("*.html")):
        def swap(m):
            src = SRC.search(m[0])
            name = norm(unquote(html.unescape(src[1])).rsplit("/", 1)[-1]) if src else ""
            if name not in videos:
                print(f"{page.name}: still local: {name}")
                return m[0]
            print(f"{page.name}: now on Vimeo: {name}")
            return (
                f'<iframe id="{m[1]}" src="{player_url(videos[name], m[0])}" title="Video" '
                f'style="{frame_style(css, m[1])}" allow="autoplay; fullscreen; picture-in-picture; encrypted-media" '
                'allowfullscreen="allowfullscreen" '
                'referrerpolicy="strict-origin-when-cross-origin"></iframe>'
            )

        old = read(page)
        new = VIDEO_TAG.sub(swap, old)
        if new != old:
            write(page, new)


if __name__ == "__main__":
    main()
