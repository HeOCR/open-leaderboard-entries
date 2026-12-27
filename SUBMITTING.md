# Submitting to the open leaderboard (v1)

Add exactly one file, `entries/<set>/<name-version>.json`, in the `heocr.submission.v1` format
(<https://github.com/HeOCR/heocr-bench/blob/main/docs/submission.md>). Only public sets accept submissions; today
`p-mod-open-v0` and `hw-lines-kids-dev-v1`. The file name is the reader name and version in lower case with `[a-z0-9.-]`, for example `example-ocr-1.2.json`.

```sh
python -m openlb.make_entry --dir OUT_DIR --set p-mod-open-v0 --type open --settings 'exact command and settings'   # from a heocr-bench output directory
python -m openlb.v1 check-pr --base BASE_SHA --head HEAD_SHA                                                        # what CI runs
```

CI reads your file as data from Git, never runs it, and scores it with the scorer pinned in `requirements-v1.txt`.
After a merge, `board/rows-v1.json` is rebuilt from every entry; the site builder reads that file.
