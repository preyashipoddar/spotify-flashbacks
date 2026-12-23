# Spotify Flashbacks: finding "eras" in listening data

Flashbacks is a product concept I designed for Spotify. A year after a chapter of your life, it brings back the songs you had on repeat then, like Google Photos memories for music.

The feature only works if eras can be found automatically from listening history. This repo is how I tested that.

- **Clickable prototype:** [main flow](https://claude.ai/artifact/W71DPAQXV8y3q7bcQLiPJk#play-Notification) · [dates version](https://claude.ai/artifact/W71DPAQXV8y3q7bcQLiPJk#play-Main)
- **Notebook:** [`flashbacks_era_detection.ipynb`](flashbacks_era_detection.ipynb)

![My listening with detected chapter eras and trip eras](images/my_eras_timeline.png)

## What I found

| Approach | Result |
|---|---|
| Fixed rule: 10+ plays in 8 weeks, barely played before or after | Found 10 eras in my history, but only 1–2 felt significant. Listening spikes aren't the same as memories |
| Personal threshold: each person's own top 5% of songs | Cut my eras to 4, all real. On 40 Last.fm users, 31 got an era instead of 24 |
| Trip detector: songs played a lot while away from home, rarely around it | Found a 6-day trip to Kenya and a summer in Seattle. Most trips had no soundtrack, so they correctly get no flashback |
| Topic modelling (LDA), no thresholds or labels | Found my strongest eras with no hand-tuning, but results changed between runs. Better for grouping songs inside an era than for deciding what counts as one |

**Other lessons**
- Location is good at telling *away from home*, bad at telling *where*: IP data placed my Seattle summer mostly in Oregon and Illinois.
- Album binges and focus sounds can look like eras, so ranking and a non-music filter matter.

## Data

No listening data is in this repo.

1. **My Spotify Extended Streaming History.** Requested from Spotify's [Account Privacy page](https://www.spotify.com/account/privacy/). Before anything left my laptop, `scripts/clean_spotify_with_region.py` turned each IP address into a rough state or country using an offline database, then deleted the IP. Only time, song, artist, album, play length, skips and rough location were kept.
2. **[Last.fm 1K](https://zenodo.org/records/6090214)** (Òscar Celma, 2010): full listening histories of about 1,000 users up to 2009, for non-commercial use. `scripts/make_lastfm_sample.py` takes a sample of 40 users.

## Run it on your own data

```bash
pip install -r requirements.txt

# 1. Put your Streaming_History_Audio_*.json files in this folder, then either:
python3 scripts/clean_spotify_history.py          # keeps country only
python3 scripts/clean_spotify_with_region.py      # adds state/city from IP (needs the free DB-IP City Lite .mmdb)

# 2. Rename the output to spotify_clean_region.csv.gz, put lastfm_sample.tsv.gz next to it (from make_lastfm_sample.py), and open the notebook
```

## Files

| File | What it does |
|---|---|
| `eras.py` | Rule-based detection: chapter eras (personal threshold) and trip eras |
| `lda.py` | Topic-model (LDA) version of era detection |
| `flashbacks_era_detection.ipynb` | The full analysis, with results and notes |
| `scripts/` | Data cleaning that runs on your own computer, so personal data never leaves it |

IP location data by [DB-IP.com](https://db-ip.com) (CC BY 4.0).

---

Built by Preyashi Poddar · [Portfolio](https://preyashipoddar.github.io)
