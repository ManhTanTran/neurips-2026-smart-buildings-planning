# Kaggle submission interface

**Checked:** 2026-12-01. **Notebook artifact:** `kaggle_submission/neurips_2026_smart_buildings_hybrid_p5.ipynb`.

## Contract verified on the competition page

- The competition accepts one Kaggle Notebook. The Data tab does not provide a static test CSV or a separate prediction-file template; the official inference server invokes the policy. See the [competition Data tab](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/data).
- The public [TransferPolicy example notebook](https://www.kaggle.com/code/ayushrai1114/transferpolicy-notebook) subclasses `smart_buildings_inference_server.Policy`, initializes it with `(building_meta_data, action_spec)`, implements `get_action(obs)`, and starts `SmartBuildingsInferenceServer(...).run(competition_data_folder=...)`.
- The policy returns a mapping with `continuous_action` and `discrete_action`. Their sizes and bounds are supplied through `action_spec` at runtime; they depend on the building's AHU/zone layout. The packaged adapter checks shape, finiteness, and both action bounds before returning.
- Running the notebook selects a public sample scenario. Kaggle uses the same policy interface for the hidden evaluation scenarios. The notebook does not contain hidden data or write a prediction CSV.
- The [competition overview](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/overview) lists a nine-hour notebook runtime limit and offline execution. The notebook embeds the selected policy sources and makes no network requests or package installations.

## Packaging decisions

- The notebook embeds `policy_features.py` and `hybrid_policy.py` from the source checkout used by the official local P5 simulator run. Source hashes and the selected controller configuration are recorded in `kaggle_submission/policy_source_manifest.json`.
- It writes those two files under `/kaggle/working/smart_buildings/baselines`, extends that package path to the competition's bundled `smart_buildings` package for other simulator modules, and imports the official inference server from the competition input folder.
- The controller configuration is the locked P5 selection `trial-01-reheat_mode-binary`; there is no model file or dependency on the research dataset.
- No Kaggle rules acceptance, notebook publication, or submission was performed during this interface audit. A later user-provided submission screenshot and notebook-file check are recorded in `reports/submission/kaggle_result.json`.

## Local checks

`research/submission/validate_notebook.py` compiles every code cell, verifies the embedded source payload, and constructs the notebook adapter against the official local simulator for each available training building group plus Fairbanks and Phoenix weather scenarios. The validation record is `reports/submission/notebook_validation.json`.

The Kaggle inference-server Python package and hidden scenarios are not available in the local starter-kit checkout. Local validation covers policy construction and action behavior through the official simulator; a later user-provided Kaggle submissions screenshot records a successful run with score 0.05893. The exact Kaggle server logs and per-scenario hidden-evaluation outputs were not available for independent inspection.
