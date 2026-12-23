"""Clean your Spotify history AND turn each IP address into a rough region, on your Mac.

The IP address is looked up in a free offline database on your own computer and
then thrown away. The file you upload has only the region (US state or
province) and city, never the IP.

One-time setup:
  1. Download the free database "IP to City Lite" in MMDB format:
       https://db-ip.com/db/download/ip-to-city-lite
     (tick the licence box, pick the .mmdb.gz file, about 120 MB)
     Unzip it (double-click) so you have a file like dbip-city-lite-2026-12.mmdb
  2. Put that .mmdb file, this script and your Streaming_History_Audio_*.json
     files in the same folder.
  3. In Terminal, install the small reader library once:
       pip3 install maxminddb

Run:
  python3 clean_spotify_with_region.py
Upload the file it makes: spotify_clean_region.csv.gz

IP location data by DB-IP.com (CC BY 4.0). It is roughly right for state and
often wrong for city, and mobile data or a VPN can place you somewhere else.
"""

import csv
import glob
import gzip
import json
import os
import sys

try:
    import maxminddb
except ImportError:
    sys.exit("Please run:  pip3 install maxminddb   and then run this script again.")

KEEP = ["ts", "master_metadata_track_name", "master_metadata_album_artist_name",
        "master_metadata_album_album_name", "ms_played", "skipped", "reason_end",
        "shuffle", "conn_country"]
NAMES = ["ts", "track", "artist", "album", "ms_played", "skipped", "reason_end",
         "shuffle", "country", "region", "city"]
OUTPUT = "spotify_clean_region.csv.gz"

dbs = sorted(glob.glob("*.mmdb"))
if not dbs:
    sys.exit("Couldn't find the .mmdb database file in this folder. See the setup steps at the top of this script.")
files = sorted(glob.glob("Streaming_History_Audio_*.json"))
if not files:
    sys.exit("Couldn't find any Streaming_History_Audio_*.json files in this folder.")

reader = maxminddb.open_database(dbs[-1])
cache = {}


def locate(ip):
    """Return (region, city) for an IP, or blanks if unknown."""
    if not ip:
        return "", ""
    if ip not in cache:
        try:
            rec = reader.get(ip) or {}
        except ValueError:
            rec = {}
        subs = rec.get("subdivisions") or [{}]
        region = subs[0].get("names", {}).get("en", "")
        city = (rec.get("city") or {}).get("names", {}).get("en", "")
        cache[ip] = (region, city)
    return cache[ip]


rows = found = 0
with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="") as out:
    writer = csv.writer(out)
    writer.writerow(NAMES)
    for path in files:
        with open(path, encoding="utf-8") as f:
            for play in json.load(f):
                if not play.get("master_metadata_track_name"):
                    continue  # podcasts and audiobooks
                ip = play.get("ip_addr") or play.get("ip_addr_decrypted")
                region, city = locate(ip)
                found += bool(region)
                writer.writerow([play.get(k) for k in KEEP] + [region, city])
                rows += 1
reader.close()

size_mb = os.path.getsize(OUTPUT) / 1_000_000
print(f"Done: {rows:,} song plays -> {OUTPUT} ({size_mb:.1f} MB)")
print(f"Region found for {found / max(rows, 1):.0%} of plays. No IP addresses are in the file.")
