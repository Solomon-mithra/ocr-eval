# OCR Eval

[Compare OCR models](https://solomon-mithra.github.io/ocr-eval/) on receipts, bank statements, contracts and purchase orders. Each result pairs the original image with the model output, verified text and a review of the errors.

**GLM-OCR matched 73 of 78 fields (93.6%)** across nine documents. Only two of its nine transcriptions matched the full reference text.

[![Field accuracy on office documents. GLM-OCR 93.6%, Qwen3-VL 76.9%, Gemma 3 74.4%.](docs/preview.png)](https://solomon-mithra.github.io/ocr-eval/)

## Office document results

| Model on Hugging Face | Developer | Ollama download | Fields matched | Field accuracy | Exact pages |
| :--- | :--- | ---: | ---: | ---: | ---: |
| [GLM-OCR 0.9B](https://huggingface.co/zai-org/GLM-OCR) | Z.ai | [2.66 GB](https://ollama.com/library/glm-ocr:latest) | 73/78 | **93.6%** | 2/9 |
| [Qwen3-VL 2B Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct) | Alibaba | [1.93 GB](https://ollama.com/library/qwen3-vl:2b-instruct) | 60/78 | 76.9% | 1/9 |
| [Gemma 3 4B](https://huggingface.co/google/gemma-3-4b-it) | Google | [3.35 GB](https://ollama.com/library/gemma3:4b) | 58/78 | 74.4% | 0/9 |

Field accuracy measures how often a selected value appears exactly in the transcription. These scores exclude common table and bold formatting. The [interactive report](https://solomon-mithra.github.io/ocr-eval/) also scores raw responses. A failed page earns zero matches.

## What a perfect field score can miss

Each transcription below matched all nine selected fields. A review of the full page caught errors elsewhere.

- [Office lease](https://solomon-mithra.github.io/ocr-eval/#legal-lease/gemma3:4b) · Gemma 3 changed a clause reference from 5.2(f) to 5.3(c).
- [Bank statement](https://solomon-mithra.github.io/ocr-eval/#bank-sutton/glm-ocr:latest) · GLM-OCR dropped seven asterisks that mark credit balances.
- [Consent decree](https://solomon-mithra.github.io/ocr-eval/#legal-penalties/qwen3-vl:2b-instruct) · Qwen3-VL invented line numbers from 25 through 351.

[Document sources](benchmarks/office/README.md) · [Synthetic pages](https://solomon-mithra.github.io/ocr-eval/controls/) · [Qwen retest](https://solomon-mithra.github.io/ocr-eval/repetition/) · [Methodology and reproduction guide](docs/benchmark.md)
