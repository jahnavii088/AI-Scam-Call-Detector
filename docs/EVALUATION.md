# Synthetic model evaluation

The December 2026 local run used Faster-Whisper tiny on CPU with known language hints. [Scripts](../datasets/scripts.csv) contain 20 English utterances, one Hindi example and one Telugu example. All are original synthetic scripts. eSpeak NG synthesizes them locally. No human recordings or private customer data were collected. Each entire single-utterance clip is the reference interval. The [raw observations](predictions.json) include automatic transcripts, features, intervals, labels and matches.

The English sets have 8 training, 4 validation and 8 test scripts. The generator keeps voice preset and script disjoint across splits. Synthetic variants can still share an underlying engine or voice. Each English split has equal numbers of scam and legitimate cases. Half the clips receive seeded Gaussian noise. Each test voice contributes two positive and two negative examples. All scores below describe this exercise alone.

## Held-out English results

| Approach | Accuracy | Precision | Recall | F1 | ROC-AUC | False positive rate | False negative rate | TN / FP / FN / TP |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Transcript classifier | .75 | .667 | 1 | .80 | .688 | .50 | 0 | 2 / 2 / 0 / 4 |
| Acoustic classifier | .50 | .50 | .75 | .60 | .562 | .75 | .25 | 1 / 3 / 1 / 3 |
| Combined classifier | .50 | .50 | .75 | .60 | .625 | .75 | .25 | 1 / 3 / 1 / 3 |
| Application rules | .75 | .75 | .75 | .75 | .781 | .25 | .25 | 3 / 1 / 1 / 3 |

The three experimental classifiers fit logistic regression on word unigrams and bigrams weighted by TF-IDF, standardized acoustic features, or their concatenation. Training alone fits the vocabulary and scaler. Validation accuracy was 4/4 for text and the rules, 2/4 for both alternatives. The production path uses fixed rules. A score above 30 counts as a positive for this comparison. All eight English test examples received a score.

The experiment provides no support for giving acoustic measurements risk points. One changed decision moves accuracy by 12.5 percentage points. Separating the data by synthetic voice gives 4/4 correct on en+m3 and 2/4 on en-us+f5. Clean clips scored 2/4 and noisy clips 4/4. Different scripts confound those comparisons. No accent or noise robustness conclusion follows.

## Transcription, latency and evidence

Mean per-clip word error rate was 27.6% on validation and 10.9% on the English test set. Median warm test time was 0.298 seconds per short utterance for transcription, feature extraction and rules, excluding upload, queuing, cold start and narrative generation. The single Hindi and Telugu samples each had 100% word error under the script’s normalization. The system withholds scores for these languages.

Three of four positive English test examples included the reference phrase in extracted evidence. The recognizer transcribed “Claim your prize” as “Clean your price,” missing the prize signal. A legitimate training session asked the recipient to share their screen and triggered a false alarm. The smoke test checks that every flagged span occurs in the cited transcript segment. That check alone cannot measure exact word alignment or correctness against the audio.

The optional AI explanation path has controlled-response tests for invalid references and excluded transcript text. Live generated report quality has not been measured. Future review should independently label real, authorized conversations, reserve speakers and conversations across splits, and have two reviewers assess every claim, supporting interval, practical advice and omitted risk. Include multilingual and mixed-language recordings and noise-matched pairs before adjusting thresholds.

## Reproduction

From the repository root with the backend environment active, run the following commands. The second command rewrites predictions.json. Model versions, synthesis engine and hardware affect measurements.

```sh
python -m pip install -r ai/evaluation/requirements.txt
WHISPER_MODEL=tiny python -m ai.evaluation.run
```
