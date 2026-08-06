# tokest

Estimate token counts per file with a pluggable heuristic. Each run is saved to SQLite so you can compare models later.

```sh
python -m tokest docs --model heuristic-v1
```

The default heuristic counts words and punctuation. It is a fast approximation, not a full tokenizer.

```text
docs/guide.md        124
docs/api.md           88
total                212
```

Run the tests with:

```sh
python -m unittest discover -s tests
```
