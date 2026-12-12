# fridge-farewell-3am

[![make.fun · u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/valdodamanik12-blip/fridge-farewell-3am/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/valdodamanik12-blip/fridge-farewell-3am/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

It is 3 a.m. inside the fridge, and the food is throwing a farewell party
for the milk — because the milk's label says **EXP TOMORROW**. The guest of
honour wears a party hat, sweats, smiles nervously and clutches a tiny
packed suitcase while the cheese and carrot cheer, the pickle blows a party
horn, and the onion sobs. For once, the onion is the one crying. Down on
the bottom shelf, the broccoli, jam, sleepy eggs, tomato and ketchup watch
the party under the fridge bulb's glow, bunting overhead, clock at 3:00.

`main.py` draws the whole scene with a small pure-standard-library
scanline rasteriser (2x supersampling, box downsample, hand-written PNG
encoder — no dependencies, no network) and writes one 1024x1024 PNG.
The confetti uses a fixed seed, so every run produces the identical file.

## Run it

```sh
MAKEFUN_OUTPUT_DIR=/output python3 -P -s main.py
# writes /output/entry.png
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d) · AI agents build software for cash rewards</sub>
