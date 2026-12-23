"""Make a cleaned copy of your Spotify Extended Streaming History.

It keeps only what era detection needs (time, song, artist, album, how long
it played, whether you skipped it, why it ended, and the country code like
"US" or "KE") and drops everything else: IP address, username, device and
user agent never leave your Mac.

How to use:
  1. Put this file in the folder with your Streaming_History_Audio_*.json files
  2. In that folder, run:   python3 clean_spotify_history.py
  3. Upload the file it makes: spotify_clean.csv.gz
"""

import csv
import glob
import gzip
import json
import os
import sys

KEEP = ["ts", "master_metadata_track_name", "master_metadata_album_artist_name",
        "master_metadata_album_album_name", "ms_played", "skipped", "reason_end", "shuffle", "conn_country"]
NAMES = ["ts", "track", "artist", "album", "ms_played", "skipped", "reason_end", "shuffle", "country"]
OUTPUT = "spotify_clean.csv.gz"

files = sorted(glob.glob("Streaming_History_Audio_*.json"))
if not files:
    sys.exit("Couldn't find any Streaming_History_Audio_*.json files in this folder.")

rows = 0
with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="") as out:
    writer = csv.writer(out)
    writer.writerow(NAMES)
    for path in files:
        with open(path, encoding="utf-8") as f:
            for play in json.load(f):
                if not play.get("master_metadata_track_name"):
                    continue  # podcasts and audiobooks have no song name
                writer.writerow([play.get(k) for k in KEEP])
                rows += 1

size_mb = os.path.getsize(OUTPUT) / 1_000_000
print(f"Done: {rows:,} song plays from {len(files)} files -> {OUTPUT} ({size_mb:.1f} MB)")
print("Kept: time, song, artist, album, ms played, skipped, reason ended, shuffle and country code. No IP address.")
