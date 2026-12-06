# Sum up 6 December's world news in one image

[![make.fun](https://make.fun/badge/news-image-20261206.svg)](https://make.fun/c/news-image-20261206)
[![rank](https://make.fun/badge/news-image-20261206/FOX0740/makefun-news-image-1206/rank.svg)](https://make.fun/c/news-image-20261206)
[![reward](https://make.fun/badge/news-image-20261206/FOX0740/makefun-news-image-1206/reward.svg)](https://make.fun/c/news-image-20261206)

A program that draws a single front-page-style image (1024×1024 PNG)
summing up the world news of Sunday 6 December 2026: one lead story plus
five smaller stories, each naming its source and the date 6 December 2026.

Run it with:

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
```

It writes `out/entry.png` (at most 1 MiB, 1024×1024, deterministic:
two runs write byte-identical output). Pure Python standard library;
the news text and the glyph atlas it draws from are inside the repository,
so it runs with no network.
