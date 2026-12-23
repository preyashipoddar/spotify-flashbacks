"""Cut the Last.fm 1K listening file down to a small sample you can upload.

How to use (Mac Terminal or Windows Command Prompt):
  1. Put this file in the same folder as
     userid-timestamp-artid-artname-traid-traname.tsv
  2. In that folder, run:   python3 make_lastfm_sample.py
     (on Windows, try:      python make_lastfm_sample.py)
  3. Upload the file it makes: lastfm_sample.tsv.gz

It keeps 40 users spread across the dataset, drops the long ID columns,
and compresses the result, so it should end up small enough to attach.
"""

import gzip
import os
import sys

SOURCE = "userid-timestamp-artid-artname-traid-traname.tsv"
OUTPUT = "lastfm_sample.tsv.gz"

# Every 25th user id: user_000001, user_000026, ... (40 users in total)
KEEP = {f"user_{n:06d}" for n in range(1, 1001, 25)}

if not os.path.exists(SOURCE):
    sys.exit(f"Couldn't find {SOURCE}. Put this script in the same folder as that file.")

kept = 0
users = set()
with open(SOURCE, encoding="utf-8", errors="replace") as src, \
        gzip.open(OUTPUT, "wt", encoding="utf-8") as out:
    out.write("user\ttimestamp\tartist\ttrack\n")
    for line in src:
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 6 or parts[0] not in KEEP:
            continue
        user, ts, _artist_id, artist, _track_id, track = parts[:6]
        out.write(f"{user}\t{ts}\t{artist}\t{track}\n")
        kept += 1
        users.add(user)

size_mb = os.path.getsize(OUTPUT) / 1_000_000
print(f"Done: {kept:,} listens from {len(users)} users -> {OUTPUT} ({size_mb:.1f} MB)")
