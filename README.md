# HeOCR open leaderboard

**🌐 Website: [heocr.org](https://heocr.org)** · [Benchmarks](https://heocr.org/benchmarks.html)

How well open OCR readers read Hebrew, on public sets. Each reader's outputs are one JSON file, sent in a pull request and scored
here by CI with a pinned scorer, [heocr-bench](https://github.com/HeOCR/heocr-bench).

- **Send a reader's outputs:** [SUBMITTING.md](SUBMITTING.md).
- **The board:** <https://heocr.org/en/open-leaderboard> ([עברית](https://heocr.org/open-leaderboard)).
- **Sets:** `p-mod-open-v0`, modern documents as scans and phone photos, and `hw-lines-kids-dev-v1`, 90 handwritten lines by one child.
  Their images and reference texts are public.
- `entries/<set>/<name-version>.json`: one file per reader version. `board/rows-v1.json`: scored again from every entry after each merge.
- HeOCR also makes some of the readers listed here. Every row can be checked: the outputs, the settings and the scorer are public.
