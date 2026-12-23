"""Unsupervised era detection with topic modelling (LDA).

Each week of listening is a document and each song is a word. LDA finds groups
of songs played in the same weeks; a group whose plays are packed into a short
stretch of time is a candidate era.
"""

from functools import lru_cache

import numpy as np
import pandas as pd
from sklearn.decomposition import LatentDirichletAllocation

from eras import song_keys


@lru_cache(maxsize=2)
def week_song_matrix(path="spotify_clean_region.csv.gz", min_plays=5):
    raw = pd.read_csv(path)
    raw["ts"] = pd.to_datetime(raw["ts"], utc=True)
    me = raw[raw["ms_played"] >= 30_000].dropna(subset=["artist", "track"]).copy()
    me["key"] = song_keys(me)
    me["week"] = me["ts"].dt.tz_convert(None).dt.to_period("W").dt.start_time
    counts = me.groupby("key").size()
    keep = counts[counts >= min_plays].index
    m = me[me["key"].isin(keep)].groupby(["week", "key"]).size().unstack(fill_value=0)
    names = me.drop_duplicates("key").set_index("key")[["track", "artist"]]
    return m, names


def run(k, seed=0, path="spotify_clean_region.csv.gz", window_weeks=10):
    """Fit LDA with k topics and describe each topic's time span and top songs.

    concentration = share of a topic's plays inside its busiest `window_weeks` weeks.
    """
    m, names = week_song_matrix(path)
    lda = LatentDirichletAllocation(n_components=k, learning_method="batch", max_iter=60,
                                    random_state=seed, doc_topic_prior=0.1, topic_word_prior=0.05)
    shares = lda.fit_transform(m.values)
    mass = shares * m.values.sum(1, keepdims=True)
    rows = []
    for t in range(k):
        s = pd.Series(mass[:, t], index=m.index)
        total = s.sum()
        if total < 80:
            continue
        rolling = s.rolling(window_weeks, min_periods=1).sum()
        end = rolling.idxmax()
        window = s.loc[:end].tail(window_weeks)
        active = window[window > window.max() * 0.15]
        top = np.argsort(lda.components_[t])[::-1][:4]
        rows.append({
            "topic": t, "plays": int(total), "concentration": round(rolling.max() / total, 2),
            "start": active.index.min().date(), "end": (active.index.max() + pd.Timedelta(days=6)).date(),
            "songs": "; ".join(f"{names.loc[m.columns[i], 'track']} ({names.loc[m.columns[i], 'artist']})" for i in top),
        })
    return pd.DataFrame(rows).sort_values("start")
