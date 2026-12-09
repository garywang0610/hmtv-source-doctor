#!/usr/bin/env python3
"""Fetch, verify and merge Hong Kong/Macao/Taiwan live sources."""
import json
import os
import re
import subprocess
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

SOURCES = [
    ("jams", "https://raw.githubusercontent.com/jamsluuuuu/iptv/main/china-hk-mo-tw-live.m3u"),
    ("psd", "https://raw.githubusercontent.com/psdonald/iptv-auto/main/output/hk.m3u"),
    ("kw", "https://raw.githubusercontent.com/kimwang1978/collect-txt/main/"
            + urllib.parse.quote("专区/♪港澳台.txt")),
]
OUT = os.environ.get("OUT", "live.m3u")
STATUS = os.environ.get("STATUS", "status.json")
TIMEOUT = int(os.environ.get("CHECK_TIMEOUT", "4"))
WORKERS = int(os.environ.get("MAX_WORKERS", "24"))
MIN_KEEP = int(os.environ.get("MIN_KEEP", "20"))
UA = "Mozilla/5.0 (compatible; source-doctor/1.0)"


def curl(url, timeout, use_range=False):
    cmd = ["curl", "-L", "-sS", "--max-time", str(timeout), "-A", UA]
    if use_range:
        cmd += ["-r", "0-1023"]
    cmd.append(url)
    result = subprocess.run(cmd, capture_output=True, timeout=timeout + 5)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", "ignore").strip()[:200])
    return result.stdout


def fetch(url):
    return curl(url, 30).decode("utf-8", "ignore")


def parse(text):
    lines = text.splitlines()
    items = []
    for i, line in enumerate(lines):
        line = line.strip()
        url = ""
        name = ""
        if line.startswith("#EXTINF:"):
            match = re.search(r",(.*)$", line)
            name = match.group(1).strip() if match else ""
            for nxt in lines[i + 1:i + 5]:
                candidate = nxt.strip()
                if candidate and not candidate.startswith("#"):
                    url = candidate
                    break
        elif line and not line.startswith("#") and "://" in line:
            url = line
            name = lines[i - 1].strip().lstrip("#").strip() if i > 0 else line
        if url.startswith("http"):
            items.append((name or url, url))
    return items


def normalize(name):
    return re.sub(r"[\s\-_()（）\[\]【】]+", "", name).lower()


def usable(item):
    name, url = item
    blob = (name + " " + url).lower()
    if "geo-blocked" in blob or "geo_locked" in blob or "geoblock" in blob:
        return False
    try:
        return len(curl(url, TIMEOUT, use_range=True)) > 0
    except Exception:
        return False


def main():
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")
    all_items, source_stats = [], []
    for label, url in SOURCES:
        try:
            parsed = parse(fetch(url))
            source_stats.append({"name": label, "ok": True, "parsed": len(parsed)})
            all_items.extend(parsed)
        except Exception as exc:
            source_stats.append({"name": label, "ok": False, "error": str(exc)[:200]})

    seen_name, seen_url = set(), set()
    unique = []
    for name, url in all_items:
        key, urlkey = normalize(name), url.strip()
        if key in seen_name or urlkey in seen_url:
            continue
        seen_name.add(key)
        seen_url.add(urlkey)
        unique.append((name, urlkey))

    kept = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(usable, item): item for item in unique}
        for future in as_completed(futures):
            if future.result():
                kept.append(futures[future])

    kept.sort(key=lambda x: x[0])
    status = {
        "updated_at": now,
        "sources": source_stats,
        "parsed": len(all_items),
        "unique": len(unique),
        "kept": len(kept),
        "removed": len(unique) - len(kept),
    }
    print(json.dumps(status, ensure_ascii=False))

    if len(kept) < MIN_KEEP:
        status["error"] = "too few usable channels; previous list kept"
        with open(STATUS, "w", encoding="utf-8") as fh:
            json.dump(status, fh, ensure_ascii=False, indent=2)
        sys.exit(1)

    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("#EXTM3U\n")
        fh.write(f"# 自动测活更新: {now}  可用 {len(kept)} 条\n")
        for name, url in kept:
            fh.write(f"#EXTINF:-1,{name}\n{url}\n")
    with open(STATUS, "w", encoding="utf-8") as fh:
        json.dump(status, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
