# OCR Eval

**[Explore the Windows results](https://solomon-mithra.github.io/ocr-eval/)** · [Mac controls](https://solomon-mithra.github.io/ocr-eval/controls/) · [Qwen retry](https://solomon-mithra.github.io/ocr-eval/repetition/)

Benchmark local OCR and vision models on the same document images. Compare each transcription with a verified reference, inspect exact field matches, and see what an independent reviewer found when reading the original image.

**A high field score can miss a material error.** On the [office lease](https://solomon-mithra.github.io/ocr-eval/#legal-lease/gemma3:4b), Gemma 3 4B matched all nine selected fields but changed the operating charges reference from section 5.2(f) to 5.3(c). The report pairs every field check with the source image and the full response.

[![Interactive OCR report showing a receipt, field scores and transcription differences](examples/windows-office/preview.png)](https://solomon-mithra.github.io/ocr-eval/)

## Office documents

The [office suite](benchmarks/office/README.md) contains nine real pages or extracts, with 78 checks per model. The Windows run used Ollama 0.40.16 on an NVIDIA RTX 3050 Laptop GPU with 6 GB of VRAM. Each model processed each image once. One failed request received an identical retry.

| Model | Raw fields | Text-only fields | Exact pages | Complete in blind review | Failed | Median time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GLM-OCR | 62/78 | 73/78 | 2/9 | 2/9 | 0 | 4.8 s |
| Qwen3-VL 2B | 60/78 | 60/78 | 1/9 | 1/9 | 1 | Withheld |
| Gemma 3 4B | 58/78 | 58/78 | 0/9 | 0/9 | 0 | 8.2 s |

The website opens in **Text only**, a second comparison added after observing HTML and Markdown tables. Choose **Raw response** to include formatting. Both views keep the original responses and the same blind reviews. The sample is too small to rank models for an entire profession.

Astra 6.3 High reviewed all 26 returned responses without seeing model names. Three were complete, six had minor errors and 17 had major errors under the full-page rubric. A major error can include a missing page number or a changed amount. Read the evidence before deciding whether an error affects a particular workflow.

Qwen hit the token limit on the consent decree and failed on the purchase order twice because Ollama stopped a repeating answer. In a separate test on those two cases, increasing the repetition penalty to 1.1 stopped the invented number sequence on the decree. The model still omitted the line numbers and failed on the order.

## Inspect a run without models

Each saved run includes responses, model settings, scores and blind reviews. The [office benchmark](examples/windows-office/) and [repetition test](examples/windows-repetition/) ran on Windows. The [M1 controls](examples/m1/) use synthetic inputs, different output limits and different hardware. Compare models within each run.

Rebuild all three reports with [uv](https://docs.astral.sh/uv/) from the repository root. The build verifies the input fingerprints, review IDs and saved scores. No model downloads are needed.

```sh
uv sync --locked
uv run python tools/build_site.py
uv run python -m http.server 8000 --bind 127.0.0.1 --directory dist/site
```

Open [the local site](http://127.0.0.1:8000/). To produce a single portable HTML file with embedded images, replay an individual run. Open `runs/replay/report.html` directly in a browser. Only the optional original-source links need a connection.

```sh
uv run ocr-eval report examples/m1/run.json --reviews examples/m1/reviews.json --out runs/replay
```

## Run the models

Use a running [Ollama](https://ollama.com/) server with the requested models already downloaded. On the inference machine, install the three default models once.

```sh
ollama pull glm-ocr:latest
ollama pull qwen3-vl:2b-instruct
ollama pull gemma3:4b
```

For a local server the default URL is `http://127.0.0.1:11434`. For a remote server listening on its own loopback interface, forward that port in one terminal. Substitute your SSH alias for `windows-host`.

```sh
ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:11469:127.0.0.1:11434 windows-host
```

Run the benchmark in a second terminal. The explicit URL sends inference to the forwarded port. If the server is unavailable the command fails. Only image bytes, the model ID, prompt and decoding settings go to the server. The reference and field answers stay with the client.

```sh
uv run ocr-eval run --url http://127.0.0.1:11469 --manifest benchmarks/office/manifest.json --long-pages --out runs/office
```

Omit `--manifest` and `--long-pages` to run the eight original synthetic cases. Use `--case bank-chase` or repeated `--model` flags for a subset. The default context and output limits are 4,096 and 768 tokens. Dense pages use 6,144 and 1,536. GLM-OCR receives its documented [text recognition prompt](https://ollama.com/library/glm-ocr). The general vision models share one plain-text transcription prompt. All settings, prompts, model digests and case fingerprints are saved in `run.json`.

A run saves each response before moving on. Use a fresh directory per experiment. After interruption use `resume` with matching settings. Add `--retry-errors` to retry failed requests once. Previous errors remain in the record.

```sh
uv run ocr-eval resume runs/office/run.json --url http://127.0.0.1:11469 --manifest benchmarks/office/manifest.json --long-pages --retry-errors
```

## Blind review

```sh
uv run ocr-eval review runs/office/run.json --manifest benchmarks/office/manifest.json --out runs/blind
```

Give the reviewer just the blind directory. Its instructions describe the rubric and the reviewer fills in `reviews.json`. Identical outputs for the same page share an ID. A review cannot be applied to different candidate text. No judge API is called automatically.

```sh
uv run ocr-eval report runs/office/run.json --manifest benchmarks/office/manifest.json --reviews runs/blind/reviews.json
```

## Score interpretation

- **Character and word error rates** average each page's Levenshtein edit count divided by its reference length. Word units are whitespace-separated. Extra output can push either rate above 100%.
- **Exact pages** match after Unicode NFC normalization and whitespace folding. Case and punctuation count.
- **Fields** count literal reference spans anywhere on the page. Boundaries protect against many partial numeric matches. A hit alone cannot establish the correct column, party or clause.
- **Text only** removes common HTML table tags, Markdown table separators and paired bold markers. It does not correct digits, reorder rows or reconstruct blank cells.
- **Timing** measures the full request including model loading and transfer. Failed pages earn zero field and exact-page hits. Timing and error-rate averages are withheld for any model with a failed page. Truncated responses are scored as returned. A run or replay with failures exits with code 1 after writing the report.

## Extend the suite

Create a JSON array like [the synthetic manifest](benchmarks/core/manifest.json). Each case has a unique ID, title, challenge, relative PNG path, reference text and an object of named fields. Set the reading order before inference. Keep private inputs and reports out of version control. The PNGs are the benchmark inputs. Regeneration of the synthetic set with `uv run tools/make_cases.py` requires macOS system fonts.

```sh
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```
