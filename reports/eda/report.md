# P1.4 — Exploratory data analysis report

**Scope and provenance.** This report summarizes the pinned starter-kit checkout at commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`, using the P1.1 data inventory, P1.2 runtime interface inventory, P1.3 source-derived figures, and the starter-kit source. The training manifest, not a Cartesian product of buildings and strips, defines the 30 shipped scenarios (`starter-kit/smart_buildings/training_set.yaml:1-75`; `starter-kit/README.md:100-109`). P1.2 runtime shape evidence covers only the smallest and largest training buildings, and its 10-step smoke checks are interface checks rather than benchmarks (`reports/eda/interface_inventory.md:3-14,20-48`). No policy, model, training run, or performance comparison is reported here.

## A. Dataset overview

The inventory contains six training building definitions, 48 available weather presets/strips, and six station CSVs. The manifest materializes 30 distinct building–weather pairs from six buildings and five weather stations; it uses five CSV inputs and excludes Minneapolis. All 30 manifest scenarios have materialized directories and all expected scenario artifacts. Each source weather CSV has 8,760 hourly rows for 2023; each selected scenario window is 30 days (720 hourly rows), corresponding to 8,640 five-minute simulator steps (`reports/eda/data_inventory.json:683-725`; `starter-kit/README.md:100-109`; P1.3 extraction in `research/eda/plot_distributions.py:261-357`).

| Inventory item | Available | Used in shipped training manifest |
|---|---:|---:|
| Building definitions | 6 | 6 |
| Weather CSV stations | 6 | 5 |
| Weather strips/presets | 48 | 30 unique strips |
| Building–weather scenarios | 30 materialized | 30 |
| Weather samples per scenario | 8,760 rows per source CSV | 720 hourly rows per 30-day window |

The six definitions are `building_train_1`, `_2`, `_4`, `_5`, `_7`, and `_8`. Every building is paired once with each training station (Atlanta, Denver, Fairbanks, Phoenix, and Singapore); there is no shipped Minneapolis scenario and no full product of every building with every available strip. Use the manifest pairs as the unit of scenario coverage. `inventory_counts.png` shows the corresponding counts.

![Training inventory counts](figures/inventory_counts.png)

**Figure 1 — Training inventory counts.** The chart contrasts all six local building definitions, 48 available weather strips, and six station CSVs with the manifest subset of 30 strips, five CSVs, and 30 scenarios. The manifest pairs each building with each of the five included stations. This indicates that the training scenarios deliberately combine multiple building and climate contexts; it does not mean the 48 strips or six CSVs all appear in training. Counts describe dataset coverage, not independent samples or controller performance.

## B. Building, topology, and material analysis

All six buildings use composite floor-plan configurations. The YAMLs define two to four floors, 3–9 AHUs, and 30–85 zones. The room-to-AHU assignments vary by building, with at most ten zones per AHU; the P1.3 check found the materialized floor and zone maps consistent across weather scenarios for each building. The table combines the P1.1 topology and P1.3 map-derived area results (`reports/eda/data_inventory.json:82-682`; `starter-kit/smart_buildings/buildings/building_train_1.yaml:1-26` through `building_train_8.yaml:1-26`; `research/eda/plot_distributions.py:208-252`).

| Building | Floors | Building YAML grid parameters (width × height, cells) | AHUs | Zones | Zones per AHU | Total modeled interior area in stacked map (m²) |
|---|---:|---:|---:|---:|---|---:|
| `building_train_1` | 3 | 373 × 188 | 4 | 39 | 10, 10, 9, 10 | 5,668.3 |
| `building_train_2` | 2 | 420 × 301 | 9 | 85 | 6, 9, 10, 10, 10, 10, 10, 10, 10 | 9,232.4 |
| `building_train_4` | 3 | 430 × 211 | 6 | 54 | 6, 10, 9, 9, 10, 10 | 7,896.8 |
| `building_train_5` | 4 | 340 × 199 | 8 | 79 | 9, 10, 10, 10, 10, 10, 10, 10 | 6,944.7 |
| `building_train_7` | 2 | 325 × 218 | 4 | 36 | 7, 10, 10, 9 | 3,481.2 |
| `building_train_8` | 2 | 318 × 198 | 3 | 30 | 10, 10, 10 | 3,083.5 |

Area is computed from all interior cells (zone-map code `0`) in the 2-D map, using scenario `control_volume_cm = 20` (0.04 m² per cell). The map stacks floors vertically, so this is the summed modeled interior area across the stacked floors; floor count is listed separately. The width/height values in the table are the building YAML’s single-floor generation parameters, not the cropped stacked array shape. The area is not a measured gross building area or a floor-resolved survey. The figure legend identifies code `0` as interior space, `1` as wall/door barrier, and `2` as exterior space (`research/eda/plot_distributions.py:232-252,425-468`; `starter-kit/smart_buildings/smart_control/utils/floor_generator.py:962-1058`; `starter-kit/smart_buildings/training_scenarios/building_train_2/atlanta_3/config.gin:315-326`).

The P1.1 room-to-AHU mappings give these configured assignments; each range is inclusive and each `room_N` maps to a VAV/zone in the simulator (`reports/eda/data_inventory.json` `ahu_zone_assignments`; `starter-kit/smart_buildings/evaluate.py:344-371`):

| Building | AHU → configured room/zone IDs |
|---|---|
| `building_train_1` | AHU 1: room_1–room_10; 2: room_11–room_20; 3: room_21–room_29; 4: room_30–room_39 |
| `building_train_2` | AHU 1: room_1–room_6; 2: room_7–room_15; 3: room_16–room_25; 4: room_26–room_35; 5: room_36–room_45; 6: room_46–room_55; 7: room_56–room_65; 8: room_66–room_75; 9: room_76–room_85 |
| `building_train_4` | AHU 1: room_1–room_6; 2: room_7–room_16; 3: room_17–room_25; 4: room_26–room_34; 5: room_35–room_44; 6: room_45–room_54 |
| `building_train_5` | AHU 1: room_1–room_9; 2: room_10–room_19; 3: room_20–room_29; 4: room_30–room_39; 5: room_40–room_49; 6: room_50–room_59; 7: room_60–room_69; 8: room_70–room_79 |
| `building_train_7` | AHU 1: room_1–room_7; 2: room_8–room_17; 3: room_18–room_27; 4: room_28–room_36 |
| `building_train_8` | AHU 1: room_1–room_10; 2: room_11–room_20; 3: room_21–room_30 |

![Materialized floor plans and zone maps](figures/building_maps.png)

**Figure 2 — Materialized floor plans and zone maps.** Each row compares one building’s generated floor-plan and zone-map raster; the shapes and room layouts differ across buildings. These maps encode geometry and simulator zone boundaries that can inform spatial features or topology-aware models. They are generated grid representations, and the vertically stacked floors have no per-cell floor ID in the exported map, so the figure cannot support floor-specific comparisons or be read as architectural survey drawings.

![Zones served by each AHU](figures/zones_per_ahu.png)

**Figure 3 — Zones served by each AHU.** The room-to-AHU mapping ranges from 3 to 9 AHUs per building and 30 to 85 zones overall; each AHU serves 6–10 zones in these six configurations. A policy’s per-AHU and per-zone outputs therefore need to follow variable topology, with the assignment map available for aggregating or sharing information. The chart reports configured assignments only; it does not measure duct flow, zone load, or AHU capacity.

![Modeled interior area by building](figures/floor_area.png)

**Figure 4 — Building floor count and modeled interior area.** Summed interior-cell area ranges from 3,083.5 m² (`building_train_8`) to 9,232.4 m² (`building_train_2`); the labels also show two to four floors and the YAML grid parameters. This spread is a reminder to avoid treating the buildings as equal-sized systems when scaling or normalizing control features. The area is derived from 20 cm simulator control-volume cells in the stacked map; it is modeled interior area, not gross floor area, and it cannot be allocated to individual floors from this map.

Six per-building material inputs vary across the cohort. The ranges below are minima and maxima read from the six training YAML records; they retain each property’s raw model value scale. The starter-kit describes the exterior control-volume properties as effective facade parameters and ties them to envelope heat loss/capacity, while interior mass and wall properties affect coasting and inter-zone transfer (`reports/eda/data_inventory.json:82-682`; `starter-kit/smart_buildings/smart_control/utils/materials.py:1-29,40-60,102-114`).

| YAML property | Range across the six buildings | Unit and model interpretation noted in starter-kit |
|---|---:|---|
| `exterior_cv_conductivity` | 0.182–0.5479 | W/(m·K); effective exterior control-volume conductivity, influences facade U-value |
| `exterior_cv_density` | 414.816–1,967.2446 | kg/m³; effective exterior control-volume density, contributes to envelope capacity with heat capacity |
| `exterior_cv_heat_capacity` | 842.5389–972.1497 | J/(kg·K); exterior control-volume heat capacity |
| `interior_mass_cv_density` | 11.4679–35.6803 | kg/m³; effective interior mass node, affects overnight coasting |
| `interior_wall_cv_conductivity` | 0.4635–0.5807 | W/(m·K); effective interior partition heat transfer |
| `interior_wall_cv_density` | 155.0786–643.0546 | kg/m³; effective interior wall mass |

The values are model inputs, not measured building materials. The source notes that these are effective control-volume properties, that density × heat capacity feeds volumetric capacity in J/m³K, and that conductivity represents effective heat transfer rather than a handbook bulk material (`starter-kit/smart_buildings/smart_control/utils/scenario_generator.py:188-229`; `starter-kit/smart_buildings/smart_control/utils/floor_generator.py:1367-1373`). The material heatmap min–max scales each property independently across buildings; its colors do not compare magnitudes or units between different columns (`research/eda/plot_distributions.py:529-587`).

![Material parameter profiles](figures/material_profiles.png)

**Figure 5 — Building material parameter profiles.** The figure shows six YAML properties for each of the six buildings, with each cell annotated by its raw value. For example, `exterior_cv_density` spans 414.816–1,967.2446 and `interior_wall_cv_density` spans 155.0786–643.0546. Building-conditioned dynamics are a plausible modeling concern, but the plot does not establish how much any parameter changes closed-loop behavior. Fields use different dimensional units by property, and the values are effective model inputs; color is min–max normalized separately within each property, so colors cannot be compared across columns.

## C. Weather windows, outdoor temperature, humidity, and control implications

P1.3 selected each 30-day window from the weather CSV named by its scenario, beginning at that strip’s configured weather timestamp. It uses `TempC` when present (otherwise converts `TempF`) and the `Humidity` column as relative humidity. Across all 30 windows there are 21,600 hourly samples; OAT spans −42.0 to 46.1 °C and relative humidity spans 10–100%. The station table reports the minimum and maximum and the hourly mean within the six selected windows per station, not the full-year CSV mean (`research/eda/plot_distributions.py:127-143,292-357,589-633`; `starter-kit/smart_buildings/weather/csv/atlanta.csv:1-3`).

| Training weather station | Windows | Hourly samples | OAT range (°C) | Mean OAT (°C) | RH range (%) | Mean RH (%) |
|---|---:|---:|---:|---:|---:|---:|
| Atlanta | 6 | 4,320 | −3.9–35.0 | 17.83 | 17–100 | 66.28 |
| Denver | 6 | 4,320 | −12.8–37.2 | 13.64 | 10–100 | 47.18 |
| Fairbanks | 6 | 4,320 | −42.0–28.9 | −0.40 | 18–100 | 68.95 |
| Phoenix | 6 | 4,320 | 0.4–46.1 | 26.61 | 10–96 | 31.28 |
| Singapore | 6 | 4,320 | 23.0–33.7 | 27.87 | 50–100 | 81.12 |
| **All selected windows** | **30** | **21,600** | **−42.0–46.1** | **17.11** | **10–100** | **58.96** |

The window distributions cover both severe heating and hot-weather conditions, and humidity differs substantially by station. A controller intended to transfer across the training set should therefore use current observations and building context rather than assume one narrow climate regime. In the inspected runtime observations, each AHU has an outside-air temperature sensor; the flattened observation fields do not contain a relative-humidity field. The weather CSV’s RH is useful for EDA and offline diagnostics, but it is not an input available through the inspected policy observation contract (`reports/eda/interface_inventory.json` observation field lists; `starter-kit/smart_buildings/smart_control/environment/environment.py:905-935,1295-1364`).

The 30 scenario configs share the same setpoint schedule: comfort mode is 06:00–19:00 in the configured `US/Pacific` timezone; daytime heat/cool setpoints are 294/297 K (20.85/23.85 °C) and nighttime setpoints are 289/298 K (15.85/24.85 °C). The runtime also exposes `comfort_mode_now` and `comfort_mode_soon` and cyclic hour/day features. These make schedule state available without recovering it from scenario identity. Setpoint values and conversions are drawn from the scenario configs and P1.3’s schedule extraction (`starter-kit/smart_buildings/training_scenarios/building_train_2/atlanta_3/config.yaml:54-61`; `research/eda/plot_distributions.py:261-276,683-737`; `starter-kit/smart_buildings/smart_control/environment/environment.py:918-935,1316-1350`).

The CSV windows contain one source row per hour, while the scenario config sets the simulator control timestep to 300 seconds (five minutes), or 12 control steps per weather hour. This relationship was checked in the pinned source: `ReplayWeatherController` parses the CSV times as UTC and uses linear interpolation at a requested simulation timestamp; its weather getters convert `TempF` to Kelvin for temperature and return relative humidity as percent. Thus a 720-row weather window supplies time-varying weather across 8,640 control steps; the CSV does not itself contain 8,640 five-minute observations (`starter-kit/smart_buildings/smart_control/simulator/weather_controller.py:205-322`; `starter-kit/smart_buildings/training_scenarios/building_train_2/atlanta_3/config.gin:315-326`).

![Outdoor temperature and relative humidity in manifest windows](figures/weather_windows.png)

**Figure 6 — Hourly outdoor temperature and relative humidity in manifest windows.** Thirty traces show six 30-day windows for each of Atlanta, Denver, Fairbanks, Phoenix, and Singapore. The selected windows span −42.0 to 46.1 °C and 10–100% RH; Fairbanks supplies the cold extreme, Phoenix the hot extreme, and RH distributions differ substantially among stations. This climate spread motivates testing HVAC behavior across cold, hot, and humid conditions. The figure covers only the 30 manifest windows, not every available strip or the full year, and weather-only variation cannot establish controller performance; RH also is absent from the inspected observation interface.

![Configured heating and cooling setpoint envelopes](figures/setpoint_envelopes.png)

**Figure 7 — Configured heating and cooling setpoint envelopes.** The 30 configs collapse to the same schedule: comfort mode from 06:00–19:00 `US/Pacific`, with 20.85–23.85 °C daytime and 15.85–24.85 °C nighttime envelopes. Schedule state is therefore a shared control context, while weather and topology vary. The plotted values come from configuration and Kelvin-to-Celsius conversion; they are not measured room temperatures, actual occupancy, comfort violations, or runtime score outcomes.

## D. Observation, action, index, and normalization differences

The P1.2 runtime inspection deliberately chose the smallest and largest zone-count buildings. Their actual runtime shapes differ, as expected from topology; only these two buildings were runtime-checked in P1.2 (`reports/eda/interface_inventory.md:18-36`; full field/action metadata is in `reports/eda/interface_inventory.json`).

| Runtime example | AHUs (K) | Zones (V) | Observation | Discrete action | Continuous action |
|---|---:|---:|---|---|---|
| `building_train_8 / atlanta_1` | 3 | 30 | 283 `float32` fields | 4 `int32` values | 71 `float32` values |
| `building_train_2 / atlanta_3` | 9 | 85 | 703 `float32` fields | 10 `int32` values | 199 `float32` values |

For these two sampled runtime vectors, the observed field breakdown is six fields per VAV, 15 per AHU, and 58 shared building/time fields: `6V + 15K + 58`. The action contract is topology-derived: discrete dimensions are `K + 1` (one run command per AHU plus the hot-water-system run command); continuous dimensions are `3K + 2 + 2V` (three AHU settings per AHU, two hot-water settings, and two valve/damper settings per zone). The P1.2 inventory validates these action shape formulas against runtime for both endpoints. Starter-kit policy code receives `building_meta_data` and `action_spec`, so use the runtime field names and per-action indices instead of fixed offsets (`reports/eda/interface_inventory.json` `observation_field_names`, `action.layout`, and `shape_contract`; `starter-kit/README.md:124-137`; `starter-kit/smart_buildings/smart_control/environment/hybrid_action_environment.py:68-130`).

The runtime observation fields group into six values for every VAV (`V` zones), 15 values for each AHU (`K` units), and 58 shared fields in the two inspected examples: seven hot-water-system fields, 12 sine plus 12 cosine hour-of-day features, 12 sine plus 12 cosine day-of-week features, two comfort flags, and occupant count. The VAV group includes zone temperature, heat/cool setpoints, damper/reheat commands, and airflow setpoint; AHU fields include outside-air conditions and equipment state. The exact names are stored in `reports/eda/interface_inventory.json`. Relative to the reported shape, `building_train_8` has `6×30 + 15×3 + 58 = 283` fields and `building_train_2` has `6×85 + 15×9 + 58 = 703`. The `6V + 15K + 58` observation pattern is verified only for these two runtime endpoints, not asserted for every building.

The inspected action index layout is summarized below. Indices are zero-based and refer to separate discrete and continuous arrays. The full metadata-derived per-device layout is in `reports/eda/interface_inventory.json`.

| Action array | Index order from inspected runtime metadata | Example endpoints |
|---|---|---|
| Discrete, length `K+1` | AHU supervisor run commands in AHU order, followed by the HWS supervisor run command; values are 0/1. | `train_8`: AHUs 0–2, HWS 3. `train_2`: AHUs 0–8, HWS 9. |
| Continuous AHU block | For each AHU in AHU order: supply-air temperature setpoint, static-pressure setpoint, recirculation command. Each occupies 3 consecutive indices. | `train_8`: AHU 1 at 0–2; `train_2`: AHU 9 at 24–26. |
| Continuous HWS block | After the AHU block: supply-water temperature, then differential pressure. | `train_8`: 9–10; `train_2`: 27–28. |
| Continuous VAV block | After the HWS block: each VAV damper command then reheat command, following the metadata’s lexical device ordering. | `train_8`: VAV_1 at 11–12, VAV_10 at 13–14, VAV_9 at 69–70. `train_2`: VAV_1 at 29–30, VAV_10 at 31–32, VAV_9 at 197–198. |

This lexical order is why `VAV_10` precedes `VAV_2` in the observed field and action metadata. The examples describe the two checked runtime endpoints; for other buildings, resolve names and indices from that run’s metadata rather than extrapolating offsets.

The observation vector includes per-zone temperature, heat/cool setpoints, damper and reheat command, and airflow setpoint; per-AHU fields include outside-air temperature/flow and equipment state; the global fields include hot-water system, cyclic time features, comfort flags, and occupant count. Names are building-specific and lexically ordered in the inventory (for example, `VAV_10` sorts before `VAV_2`). The index-to-name mapping in `observation_field_names` and the separate action layout should be treated as the interface, not reconstructed from an assumed numeric ordering (`reports/eda/interface_inventory.json`; `starter-kit/smart_buildings/smart_control/environment/environment.py:905-935,1295-1364`).

Configured sensor measurements use standard-score normalization, `(native − mean) / standard deviation` (the metadata stores variance, so standard deviation is its square root); fields without configured normalization constants default to identity. The environment normalizes measurements before flattening the observation. For example, the inspected metadata gives zone air temperature mean 295 K / standard deviation 5 K, outside air temperature 295 K / 10 K, and damper percentage 0.5 / 0.5. Thus normalized temperature entries are unitless values, not Kelvin readings; denormalize with the matching named field’s metadata before interpreting them physically. Cyclic time features and comfort/occupancy fields are appended separately (`starter-kit/smart_buildings/smart_control/utils/observation_normalizer.py:27-87`; `starter-kit/smart_buildings/smart_control/environment/environment.py:1295-1364`; `reports/eda/interface_inventory.json` `observation.normalization_metadata`).

Continuous actions are bounded in policy space to `[-1, 1]` and mapped linearly to each field’s native range; inspected examples include AHU supply-air temperature 285–305 K, static pressure 0–2,000, and damper/reheat commands 0–1. Discrete run commands are 0/1. Consequently, zero is the midpoint for a continuous setting, not a general “off” command; index and native bounds must come from the action layout (`reports/eda/interface_inventory.md:32-36`; `starter-kit/smart_buildings/smart_control/utils/bounded_action_normalizer.py:21-84`; `starter-kit/README.md:149-157`).

## E. Data quality, units, physical-versus-modeled limits, and leakage

**Data quality.** P1.1 records no missing building/weather documents, scenario artifacts, manifest pairs, or weather CSV data gaps; the weather files have no missing values or malformed rows. The CSV header includes an unnamed first column containing row indices 0–8,759, followed by `Time`, station/location, `TempC`, `DewPointC`, `WindspeedKmph`, `Humidity`, and `TempF`. Treat that unnamed column as an index, not a physical weather feature. P1.3 additionally parses scenario timestamps and weather values when constructing the plotted windows (`reports/eda/data_inventory.json:683-725,3948-4990`; `starter-kit/smart_buildings/weather/csv/atlanta.csv:1-3`; `research/eda/plot_distributions.py:292-357`).

For source types, the CSV has timestamp and station/location text columns plus numeric weather columns; `floor_plan.npy` and `zone_map.npy` encode integer category maps; and building/scenario YAMLs hold structured numeric and categorical configuration. In the inspected runtime examples, observations are `float32`, discrete actions are `int32`, and continuous actions are `float32`. Weather units are °C/°F, km/h and RH percent as indicated by column names; temperature control/setpoint values in the runtime metadata are Kelvin. Raw normalized observations are unitless until mapped back with the correct per-field statistics.

No hidden-test data is part of this inventory or report: the summaries use the local training manifest, its materialized training scenarios, public weather/building files, and existing P1.1–P1.3 artifacts. Some quantities remain unavailable from these files: the 2-D stacked map has no per-cell floor ID; the derived area is not gross floor area; and relative humidity is present in the weather CSV but absent from the inspected policy observation fields. Material properties have different dimensional units, while the code documents them as effective control-volume values rather than measurements of real construction. P1.2 runtime verification covers only the minimum- and maximum-zone buildings.

**Units and modeled quantities.** Weather columns explicitly encode °C/°F, km/h, and humidity percent in their names/header. The P1.3 area values are derived from 20 cm map cells and are map-based rather than measured. Scenario setpoints and temperature normalization metadata use Kelvin. Material YAML fields are distinct model inputs, and the starter-kit describes exterior parameters as effective control-volume values, not handbook samples; the material figure’s colors are column-normalized. The six building layouts and zone maps are generated simulator inputs, while the weather inputs are recorded 2023 station sequences; these are not six instrumented real buildings with observed BMS histories (`starter-kit/README.md:100-109`; `starter-kit/smart_buildings/smart_control/utils/materials.py:1-29,102-114`; `research/eda/plot_distributions.py:232-252,529-587`).

**Interpretation limits and leakage risks.** The P1.3 timestamp parser treats naive timestamps as UTC for window alignment; the raw CSV timestamp strings do not include a timezone offset. The configured schedule timezone is `US/Pacific`, so calendar/weather alignment should be checked explicitly before using calendar features as a seasonal proxy (`research/eda/plot_distributions.py:127-134,324-357`; `starter-kit/smart_buildings/training_scenarios/building_train_2/atlanta_3/config.yaml:54-61,70-75`). The data inventory checks file/schema completeness, not the physical calibration of station weather or simulator parameters. The 2-D maps do not provide floor-resolved geometry, and the area result is not gross floor area.

Randomly splitting timesteps or scenario rows would make validation optimistic: the same building geometry/material settings recur across that building’s weather pairs, and station CSVs recur across buildings through different 30-day windows. The official goal is transfer to unseen buildings and weather, so future evaluation should hold out building and weather groups rather than randomly sampling adjacent rows (`starter-kit/smart_buildings/training_set.yaml:1-75`; `starter-kit/README.md:275-278`). Also note the P1.2 finding that the starter `transfer_policy.py` docstring says 271 observation fields for `building_train_8`, while the runtime inventory reports 283; prefer the runtime field names/spec and recheck other buildings before generalizing the shape (`reports/eda/interface_inventory.md:45-48`).

## F. Future ML implications

### Observed facts

- The shipped set has 30 scenarios, six building topologies, five training weather stations, and 30-day weather windows; it is a small grouped dataset rather than a large independent sample of buildings.
- Topology, materials, and the number/order of interface fields vary by building. The inspected action and observation spaces change with `K` and `V`.
- The outdoor-temperature span is wide, while relative humidity is available in the weather files but absent from the inspected policy observation fields. The same comfort schedule is configured across the 30 scenarios.
- The starter-kit explicitly targets generalization to buildings and weather not seen during training (`starter-kit/README.md:275-278`).

### Hypotheses (untested)

- A shared policy or dynamics model that reads named fields and the AHU–zone graph may transfer more cleanly than one trained on fixed vector offsets.
- Current OAT, setpoint error, comfort mode, and material/topology context may explain useful differences in demand and thermal response. The six-building material sample is too small to establish this from EDA alone.
- Humidity may matter to a future controller in humid climates, but it cannot be used by an observation-only policy unless the evaluation interface exposes it. Do not infer benefit from the weather plots alone.

### Experiments to consider (not run)

1. Build a metadata-driven feature accessor from `observation_field_names` and action indices; test it on the two runtime endpoints first, then inspect the other four buildings before treating any formula as universal.
2. Compare a simple rule-based controller with a shared learned controller using current normalized state, topology, material context, and OAT/time features. Keep RH out of the policy input unless it is available through the permitted runtime contract; it can still be used for offline error analysis.
3. For a dynamics model, align observation/action samples at the five-minute simulator step and weather inputs at their hourly timestamps; predict only future state/reward targets from information available at decision time. Keep scenario IDs, future observations, and future weather out of the input unless explicitly available at deployment.
4. Use group-based validation that holds out complete buildings and weather stations/windows, then report results by held-out group as well as the aggregate score. Do not tune on hidden evaluation data. Use the full 8,640-step scenario horizon for any later policy comparison; short smoke tests establish interface validity only (`starter-kit/README.md:100-109,157-169`; `reports/eda/interface_inventory.md:3-14`).

## Reproduction and figure inventory

The report embeds the seven existing P1.3 PNG figure families; no additional charts are introduced. Rebuild the upstream artifacts from the workspace root with the documented commands below (the P1.2 command requires its pinned Python 3.12 environment):

```powershell
python research/eda/inspect_data.py
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-eda-env'
uv sync --project starter-kit --python 3.12 --frozen --no-install-project
uv run --project starter-kit --python 3.12 --frozen --no-sync python research/eda/inspect_interface.py
python -B research/eda/plot_distributions.py
```

The embedded files are `figures/inventory_counts.png`, `figures/building_maps.png`, `figures/zones_per_ahu.png`, `figures/floor_area.png`, `figures/material_profiles.png`, `figures/weather_windows.png`, and `figures/setpoint_envelopes.png` (P1.3 figure list: `research/eda/plot_distributions.py:39-47,739-758`).

