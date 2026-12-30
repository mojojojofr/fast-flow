# Third-party software and models

The MIT license covers Fast Flow source code. The installer downloads pretrained weights separately from the publishers. Their licenses and notices remain with them. See [models.lock](models.lock) for pinned revisions, filenames and SHA-256 checksums.

| Package | Attribution and terms |
| --- | --- |
| [Parakeet TDT 0.6B v2](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8) | NVIDIA, ONNX INT8 conversion by csukuangfj. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Fast Flow downloads the conversion unchanged. |
| [FDT DistilBERT v5](https://huggingface.co/stillerman/fdt-disfluency-distilbert-66m-v5) | stillerman. The model card lists Apache 2.0 and cautions against commercial deployment as trained because its data includes DailyDialog. Review that warning before any commercial use. |
| [Proofbird GECToR English](https://huggingface.co/proofbird/gector-bert-en) | Patrick Andrew Hartnett, Proofbird. Apache 2.0. The installer retains the model LICENSE and NOTICE alongside the weights. |

Installation uses [uv](https://github.com/astral-sh/uv) to install a private CPython runtime and the [Python dependencies](requirements.txt). System components come from the Linux distribution. No Python runtime, third-party packages or model weights are committed here.
