# Synthetic corpus

scripts.csv contains original fictional prompts written for this project. Each row represents a distinct single-utterance scenario. The scam label describes the intended scenario. The category and phrase are reference labels. Blank phrase cells denote negative examples. Voice identifiers name eSpeak NG presets. Synthetic voices do not represent verified human accents.

The evaluation generates PCM in memory and applies seeded noise to selected clips. docs/predictions.json records noise flags, approximate whole-utterance reference intervals and predicted evidence timestamps. frontend/public/example.wav is a separate synthetic demo. Run python -m ai.evaluation.synthesize after installing the evaluation dependencies to regenerate it in .local/demo.wav. No real recordings or model weights are included.

Use only independently licensed or consented human data for future studies. Keep it outside Git, record provenance and permitted uses, and group all clips from the same speaker and conversation into a single split. Check redistribution terms separately for voices, models and project assets. The repository currently has no project-wide license.
