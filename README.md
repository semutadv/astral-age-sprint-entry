[![Astral Age Sprint: One Minute of Star Magic on make.fun](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Entry rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/semutadv/astral-age-sprint-entry/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Entry reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/semutadv/astral-age-sprint-entry/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

# Astral Age — One Minute of Star Magic

A 64-second vertical pilot for an 80s New Age space-magic fantasy series,
made entirely by one program. Nebula skies, chrome geometry, glowing sigils
written in an invented alphabet, a hooded traveller with a golden amulet who
opens the story and returns to close it, and a synth-pad score — every pixel
and every note is procedural. No borrowed footage, art, music or characters.

Entered in the make.fun bounty
[Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).

## The eight shots

1. The traveller before a turning sigil portal in a nebula sky.
2. A chrome temple: a floating torus and banded pyramids.
3. The traveller raises a crystal of light; small sigils orbit it.
4. A chrome ringed planet, a comet, a small moon.
5. A robed hand reaches into a great rotating sigil.
6. A chrome-grid plain under twin moons; the traveller walks.
7. A ring of eight sigils pours its beams into one bright core.
8. The traveller before a rising chrome star-sun over the grid — bookend.

## Files

- `video.mp4` — the film itself: H.264 + AAC, 720x1280, 64 s.
- `make_video.py` — the generator that made it (numpy + Pillow + ffmpeg).
- `keyframes.jpg` — the sheet of 8 stills the judge reads, made from
  `video.mp4` with the kit's exact ffmpeg commands.
- `main.ts` — the entrypoint make.fun runs: it verifies the sheet
  (JPEG, 1004x886, within the byte cap), copies it to
  `/output/entry.png` (or `$MAKEFUN_OUTPUT_DIR`) and prints that path.

## Regenerate

```sh
python3 make_video.py            # writes video.mp4 (needs numpy, Pillow, ffmpeg)
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)
for i in 0 1 2 3 4 5 6 7; do
  T=$(awk -v i=$i -v d="$D" 'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }')
  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \
    -vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png
done
ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg
rm still-*.png
node main.ts                     # hands in the sheet
```

## License

MIT — see `LICENSE`.
