# OCR Eval methodology

The [office benchmark](../benchmarks/office/README.md) covers nine document images and 78 fields. Each model receives the same images. The reference text and field values stay with the evaluator. These results describe this sample. Different layouts, languages and document types can change the ranking.

## How scoring works

- **Field accuracy** divides the number of matched values by the number of fields. A match requires the expected text somewhere on the page. Boundaries prevent many partial numeric matches. A value can match in the wrong row or column.
- **Exact pages** match the entire reference after Unicode NFC normalization and whitespace folding. Case, punctuation and reading order count.
- **Character and word error rates** divide the number of edits by the reference length and average the rates across pages. Words are whitespace-separated. Extra output can push either rate above 100%.
- **Median time** includes model loading and transfer. Compare timings within a single benchmark.
- **Failed pages** earn zero field and exact-page matches. A model with a failed page has no average error rates or median time. Partial transcriptions count as returned.

The office report opens in **Text only**. This mode removes common HTML table tags, Markdown table separators and paired bold markers. **Raw response** keeps formatting. GLM-OCR matched 62 fields with formatting and 73 without it. Both views show the original response in the Output tab.

Astra 6.3 High reviewed each original transcription against its image without seeing model names. Of 26 responses, three were complete, six had minor errors and 17 had major errors. A minor error preserves meaning. A major error changes or omits content or breaks a relationship such as a price and its item. The [review rubric](../src/ocr_eval/review.py) defines the criteria.

## Saved results

| Benchmark | Scope | Records |
| --- | --- | --- |
| [Office documents](https://solomon-mithra.github.io/ocr-eval/) | Nine real pages or extracts. One failed request received an identical retry. | [Responses, scores and reviews](../examples/windows-office/) |
| [Synthetic pages](https://solomon-mithra.github.io/ocr-eval/controls/) | Eight controlled layouts with 45 fields. | [Responses, scores and reviews](../examples/m1/) |
| [Qwen retest](https://solomon-mithra.github.io/ocr-eval/repetition/) | A repetition penalty of 1.1 stopped the invented number sequence on the decree. The purchase order still failed. | [Responses, scores and reviews](../examples/windows-repetition/) |

The model cards in the [results table](../README.md#office-document-results) describe the original models. Download sizes refer to the tested Ollama packages, in decimal gigabytes. Each run records the exact package digest, quantization, prompts and generation settings.

## Rebuild the reports

From the repository root, use [uv](https://docs.astral.sh/uv/) to verify the saved input fingerprints, review IDs and scores. This step uses the recorded responses and requires no model downloads.

```sh
uv sync --locked
uv run python tools/build_site.py
uv run python -m http.server 8000 --bind 127.0.0.1 --directory dist/site
```

Open [the local report](http://127.0.0.1:8000/). To export a single offline HTML file with embedded images, replay a saved benchmark. This example writes `runs/replay/report.html`.

```sh
uv run ocr-eval report examples/m1/run.json --reviews examples/m1/reviews.json --out runs/replay
```

## Evaluate models

Start [Ollama](https://ollama.com/) and download the three default models. The client connects to `http://127.0.0.1:11434` by default. Set `OLLAMA_URL` or use `--url` to select another server.

```sh
ollama pull glm-ocr:latest
ollama pull qwen3-vl:2b-instruct
ollama pull gemma3:4b
uv run ocr-eval run --manifest benchmarks/office/manifest.json --long-pages --out runs/office
```

Omit `--manifest` and `--long-pages` for the synthetic suite. Use `--case bank-chase` or repeat `--model` to evaluate a subset. The default context and output limits are 4,096 and 768 tokens. Dense pages use 6,144 and 1,536. GLM-OCR receives its [text recognition prompt](https://ollama.com/library/glm-ocr). The general vision models share a plain-text transcription prompt.

Use a fresh directory for each experiment. The evaluator saves responses as they arrive. Resume an interrupted run with matching settings. Add `--retry-errors` to retry failed requests once and keep the original errors. A run or replay with failures exits with code 1 after writing the report.

```sh
uv run ocr-eval resume runs/office/run.json --manifest benchmarks/office/manifest.json --long-pages --retry-errors
```

## Review transcriptions

Prepare a review packet with the document images, reference text, anonymous responses and rubric.

```sh
uv run ocr-eval review runs/office/run.json --manifest benchmarks/office/manifest.json --out runs/blind
```

Share only the packet with the reviewer. The reviewer fills in `reviews.json`. Identical outputs for the same page share an ID. The report verifies that each review belongs to the original candidate text.

```sh
uv run ocr-eval report runs/office/run.json --manifest benchmarks/office/manifest.json --reviews runs/blind/reviews.json
```

## Add documents

Use the [synthetic manifest](../benchmarks/core/manifest.json) as a template. Each case needs a unique ID, title, challenge, relative PNG path, reference text and named fields. Set the reading order before inference. Keep private inputs and reports out of version control.

```sh
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

The viewer includes [LobeHub icons](https://github.com/lobehub/lobe-icons) under the [MIT license](../src/ocr_eval/assets/LobeHub-LICENSE.txt) and [Geist](https://github.com/vercel/geist-font) under the [SIL Open Font License](../src/ocr_eval/assets/Geist-OFL.txt).
