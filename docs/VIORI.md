# ViOri v0.3.0 — Origami reference runtime

ViOri là kiến trúc ngôn ngữ thần kinh–ký hiệu dựa trên CVNSS4.0, sử dụng biểu diễn DNA âm tiết, cơ chế gấp–mở theo nhu cầu, embedding phân rã, suy luận có ràng buộc và tính toán lượng tử hóa nhằm triển khai các hệ thống ngôn ngữ tiếng Việt kích thước nhỏ trên thiết bị biên, ngoại tuyến và IoT.

## Implemented reference (Python)
- Reuses the frozen BilaTiny CVNSS4.0 codec; no changes to existing action policy, mappings or Needle adapter.
- DNA: orthographic initial, tone-stripped rime, vowel-letter sequence, consonantal coda, tone, code and exact NFC lowercase surface residual. Not a full phonemic I/M/N/C splitter. Original case/formatting is not encoded in DNA.
- Fold local corpus into observed syllables and bigram counts. Pack is versioned JSON; no third-party dictionary redistribution. Roots, syllables and ASCII keys are distinct counts. 2K roots is a target, not an asserted count.
- Unfold exact ASCII keys via binary search, with candidate overflow abstention. This opens only candidate paths, but the reference implementation still loads the pack into Python RAM.
- Restore via first-order Viterbi with smoothed bigram scores and optional learned factor scores; preserves separators and common case. Unknown inputs abstain. Output is always a suggestion, not a verified intent.
- Generate greedily using observed bigram transitions; optional factor model re-ranks those transitions. This is bounded corpus-conditioned generation, not an open-domain conversational LLM.
- FactorModel learns context/output embeddings by deterministic negative-sampling SGD. Export int8 tables; inference integer dot product plus float score combination. Features include exact surface so parameter savings must be measured. No native trit kernel yet.
- Structural protection is separate from CRC/ECC; not implemented here. Existing action gates remain mandatory; language output cannot directly execute a tool.

## Usage
```sh
pip install -e '.[test]'
viori fold data/corpus.sample.txt local.vori.json --steps 1000
viori stats local.vori.json
viori restore local.vori.json "toi yeu tieng Viet"
viori generate local.vori.json "Tôi" --max-new 12
pytest -q
```
Input should be common Vietnamese. Proper names, abbreviations, semantic ambiguity and domain shifts are not reliably resolved. The training sample is a smoke test, not an independent benchmark. Pack files are trusted local inputs; not signed or sandboxed. Limits bound counts, not physical peak RAM.

## Next milestones / release gates
1. Separate train/dev/test by document and near-duplicate groups; use licensed Vcorplus splits; measure candidate recall, syllable accuracy, CER, sentence exact match, coverage and abstentions.
2. Compare bigram, flat embedding and factorized scorer at equal vocabulary and parameter budgets. 99% syllable accuracy is an unverified research target; do not claim it from training examples.
3. Build compact indexed binary format with codec fingerprint, explicit residual indices, checksum, optional ECC; mmap/flash lookup and bounded scratch arena; no full pack materialization.
4. Validate phonological medial/nucleus and all exceptions without changing CVNSS4.0 public codes.
5. Port Rust no_std/C ABI and INT8/trit kernels; measure peak RAM, flash, latency and energy on ESP32-S3 without PSRAM. Target 32 KiB symbolic core, 100K Nano / 500K Micro model parameters, not guaranteed.
6. Add longer context, teacher distillation, calibrated abstention, independent benchmark and controlled IoT integration. Never bypass schema, policy, permissions or confirmation.
