# Sofa Fluff Denial

[![make.fun competition](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![rank](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/naiputrisan/sofa-fluff-1216/rank.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![reward](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/naiputrisan/sofa-fluff-1216/reward.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)

An original editorial-cartoon scene drawn entirely by code: a golden
retriever sits proudly — tilted halo, chin high, eyes pointedly looking
anywhere else — in the middle of an exploded sofa. Both back cushions are
ripped open with stuffing erupting, a spring boings out of one tear, the
missing seat cushion lies gutted on the floor, fluff piles cover the rug,
puffs drift through the air, the picture frame hangs crooked, the lamp
leans, and there is one piece of fluff stuck on the suspect's nose.

No speech, no text: the denial is all in the face.

## How it works

`main.py` is pure Python standard library — no Pillow, no assets, no
network. A small scanline span-fill rasteriser (ellipses, rounded
rectangles, polygons, rotated blobs, thick polylines and arcs, all with
warm-brown cartoon outlines) draws the layered scene into a 2048×2048
supersampled buffer, which is box-downsampled to 1024×1024 for clean
anti-aliased edges and encoded as PNG with a hand-rolled `zlib`/`struct`
encoder. Fluff clouds are seeded (`random.Random(20261216)`), so every run
produces the identical image.

## Run

```sh
python3 -P -s main.py   # writes /output/entry.png (1024×1024, < 1 MiB)
```

## License

MIT — see [LICENSE](LICENSE).
