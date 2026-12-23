"""Era detection for Spotify Flashbacks.

Rule (from the PRD, "starting rule, to test"):
  - A song is an era song if it was played at least MIN_PLAYS times within an
    8-week window, and fewer than QUIET_MAX times in the 6 months before the
    window and fewer than QUIET_MAX times in the 6 months after it.
  - An era is 3 or more era songs whose windows line up in time.
"""

import numpy as np
import pandas as pd

WINDOW = pd.Timedelta(weeks=8)
QUIET = pd.Timedelta(days=182)


def load_spotify(path, min_ms=30_000):
    df = pd.read_csv(path)
    df = df[df["ms_played"] >= min_ms].copy()  # Spotify counts a stream after 30 seconds
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["user"] = "me"
    cols = ["user", "ts", "artist", "track"] + [c for c in ("album", "country") if c in df.columns]
    return df[cols].dropna(subset=["ts", "artist", "track"])


def load_lastfm(path):
    df = pd.read_csv(path, sep="\t", quoting=3, on_bad_lines="skip")
    df["ts"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    return df[["user", "ts", "artist", "track"]].dropna()


def best_window(times, window=WINDOW):
    """Return (count, start, end) of the window with the most plays."""
    t = times.values
    j = np.searchsorted(t, t + np.timedelta64(window), side="right")
    counts = j - np.arange(len(t))
    i = int(np.argmax(counts))
    return int(counts[i]), times.iloc[i], times.iloc[j[i] - 1]


def song_keys(plays):
    return plays["artist"].str.lower().str.strip() + " — " + plays["track"].str.lower().str.strip()


def personal_threshold(plays, pct=99, window=WINDOW, floor=5):
    """The peak play count that puts a song in this listener's top (100 - pct)% of songs."""
    peaks = []
    for _, g in plays.assign(key=song_keys(plays)).groupby("key"):
        if len(g) >= 2:
            peaks.append(best_window(g["ts"].sort_values().reset_index(drop=True), window)[0])
    return max(floor, int(np.ceil(np.percentile(peaks, pct)))) if peaks else floor


def era_songs(plays, min_plays=10, quiet_max=2, data_start=None, data_end=None,
              window=WINDOW, quiet_frac=None):
    """Find era songs for one user's plays.

    min_plays: a number, or "p99" / "p98" etc. for a personal threshold.
    quiet_frac: if set, "quiet" means fewer than this share of the peak's plays
    (instead of the fixed quiet_max) in the 6 months before and after.
    """
    if isinstance(min_plays, str):
        min_plays = personal_threshold(plays, float(min_plays[1:]), window)
    data_start = data_start or plays["ts"].min()
    data_end = data_end or plays["ts"].max()
    plays = plays.assign(key=song_keys(plays))
    out = []
    for key, g in plays.groupby("key", sort=False):
        if len(g) < min_plays:
            continue
        times = g["ts"].sort_values().reset_index(drop=True)
        n, start, end = best_window(times, window)
        if n < min_plays:
            continue
        # We can only judge "quiet afterwards" if 6 months of data exist after the window.
        if end + QUIET > data_end:
            continue
        before = ((times >= start - QUIET) & (times < start)).sum()
        after = ((times > end) & (times <= end + QUIET)).sum()
        limit = max(quiet_max, quiet_frac * n) if quiet_frac else quiet_max
        if before >= limit or after >= limit:
            continue
        out.append({
            "artist": g["artist"].iloc[0], "track": g["track"].iloc[0],
            "plays_in_window": n, "start": start, "end": end,
            "plays_before": int(before), "plays_after": int(after),
            "plays_total": len(times),
            "before_unknown": start - QUIET < data_start,
        })
    return pd.DataFrame(out)


def group_eras(songs, gap_days=28, min_songs=3):
    """Group era songs whose peak windows sit close together into eras."""
    if songs.empty:
        return []
    s = songs.assign(mid=songs["start"] + (songs["end"] - songs["start"]) / 2).sort_values("mid")
    eras, current = [], [s.iloc[0]]
    for _, row in s.iloc[1:].iterrows():
        if (row["mid"] - current[-1]["mid"]).days <= gap_days:
            current.append(row)
        else:
            eras.append(current)
            current = [row]
    eras.append(current)
    result = []
    for e in eras:
        if len(e) < min_songs:
            continue
        df = pd.DataFrame(e).sort_values("plays_in_window", ascending=False)
        start = df["start"].median()
        end = df["end"].median()
        result.append({
            "start": start, "end": end, "n_songs": len(df),
            "songs": df[["track", "artist", "plays_in_window", "plays_before", "plays_after"]].reset_index(drop=True),
            "anniversary": (start + (end - start) / 2) + pd.DateOffset(years=1),
        })
    return result


def era_name(era):
    s, e = era["start"], era["end"]
    if s.year == e.year and s.month == e.month:
        return f"Your {s:%b %Y} era"
    if s.year == e.year:
        return f"Your {s:%b} – {e:%b %Y} era"
    return f"Your {s:%b %Y} – {e:%b %Y} era"


def detect(plays, **kw):
    gap = kw.pop("gap_days", 28)
    min_songs = kw.pop("min_songs", 3)
    return group_eras(era_songs(plays, **kw), gap_days=gap, min_songs=min_songs)


# ---------------------------------------------------------------------------
# Trip eras: songs you had on repeat while away from home
# ---------------------------------------------------------------------------

US_STATES = {"Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
    "District of Columbia", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas",
    "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
    "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York",
    "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island",
    "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming"}


def add_place(plays):
    """Place = US state for US plays (if a region column exists), else country."""
    if "region" in plays.columns:
        place = np.where(plays["country"] == "US", plays["region"], plays["country"])
    else:
        place = plays["country"]
    return plays.assign(place=place)


def away_periods(plays, us_level=False, max_gap_days=5, min_days=3):
    """Find stretches away from home.

    us_level=False: a day is 'away' when most plays that day came from another country.
    us_level=True:  a day is 'away' when it was in the home country but outside the home state.
    Consecutive away days (allowing short gaps) form one period.
    """
    p = add_place(plays) if us_level else plays.assign(place=plays["country"])
    home_country = plays["country"].mode()[0]
    home = p["place"].mode()[0]
    p = p.assign(day=p["ts"].dt.floor("D"))
    daily = p.groupby("day").agg(place=("place", lambda s: s.mode()[0]), country=("country", lambda s: s.mode()[0]))
    if us_level:
        # only count days placed in a real US state (IP lookups sometimes put US plays abroad)
        away = daily[(daily["country"] == home_country) & (daily["place"] != home) & daily["place"].isin(US_STATES)]
    else:
        away = daily[daily["country"] != home_country]
    periods, cur = [], []
    for day, row in away.iterrows():
        same = not cur or us_level or row["place"] == cur[-1][1]
        if cur and ((day - cur[-1][0]).days > max_gap_days or not same):
            periods.append(cur)
            cur = []
        cur.append((day, row["place"]))
    if cur:
        periods.append(cur)
    out = []
    for per in periods:
        start, end = per[0][0], per[-1][0] + pd.Timedelta(days=1)
        if (end - start).days >= min_days:
            out.append({"place": per[0][1] if not us_level else "elsewhere in " + home_country,
                        "start": start, "end": end, "days": (end - start).days})
    return pd.DataFrame(out)


def trip_songs(plays, start, end, min_plays=4, max_outside_share=0.4, around=QUIET):
    """Songs played min_plays+ times during [start, end) and mostly not in the 6 months around it."""
    k = plays.assign(key=song_keys(plays))
    during = k[(k["ts"] >= start) & (k["ts"] < end)]
    near = k[(k["ts"] >= start - around) & (k["ts"] < end + around)]
    counts = during["key"].value_counts()
    rows = []
    for key, n in counts[counts >= min_plays].items():
        total = int((near["key"] == key).sum())
        if (total - n) / total <= max_outside_share:
            r = during[during["key"] == key].iloc[0]
            rows.append({"track": r["track"], "artist": r["artist"],
                         "plays_on_trip": int(n), "plays_around": total - int(n)})
    return pd.DataFrame(rows, columns=["track", "artist", "plays_on_trip", "plays_around"])


def trip_eras(plays, us_level=False, min_songs=1, **kw):
    """Away periods that have a soundtrack."""
    out = []
    for _, per in away_periods(plays, us_level=us_level).iterrows():
        songs = trip_songs(plays, per["start"], per["end"], **kw)
        out.append({**per.to_dict(), "n_songs": len(songs),
                    "songs": songs.sort_values("plays_on_trip", ascending=False).reset_index(drop=True)})
    return [t for t in out if t["n_songs"] >= min_songs], out
