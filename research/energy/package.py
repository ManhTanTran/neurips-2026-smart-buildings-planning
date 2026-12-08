"""Đóng gói cục bộ ứng viên năng lượng đã qua tập phát triển."""

from contextlib import chdir
import inspect
import json

import numpy as np

from . import policies
from .external import heat_balance_dispatch
from .study import REPORTS, RUN, file_sha, policy_type
from research.occupancy.base_policy import COLD_TANK_SOURCE, ROOT, STARTER, notebook_source
from research.occupancy.benchmark_p0 import write_atomic, write_json
from research.occupancy.benchmark_recovery import read_json
from research.occupancy.expand_p3 import expanded_episodes
from research.occupancy.features import P2
from research.occupancy.package_p0 import SERVE, code_cell
from research.occupancy.package_recovery import runtime_source, weight_block


NOTEBOOK = ROOT / "kaggle_submission/smart-buildings-energy-v1.ipynb"
HELPERS = {
    policies.ColdLatestStart: ("morning_steps", "latest_targets", "live_max_flow", "offer_next_band",
                               "cold_day", "cold_outside", "cold_standby"),
    policies.HbdLatestStart: ("morning_steps", "latest_targets", "live_max_flow", "offer_next_band"),
    policies.ColdNightFlush: ("morning_steps", "cold_day", "night_window", "outdoor_plan"),
    policies.HbdNightFlush: ("morning_steps", "night_window", "outdoor_plan"),
    policies.ColdAdaptiveMargin: ("log_residual", "adaptive_margin"),
    policies.HbdAdaptiveMargin: ("log_residual", "adaptive_margin"),
}


def make_notebook(arm, reference):
    original, cold = notebook_source()
    base, *features = arm.split("-")
    includes_p6 = "p6" in features
    setup = "".join(original["cells"][1]["source"]).replace(
        "Attach the Smart Buildings competition data", "Hãy gắn dữ liệu cuộc thi Smart Buildings")
    header = ["# Smart Buildings 2026 — Điều khiển HVAC", f"Ứng viên đã xác nhận trên tập phát triển `{arm}`."]
    source = []
    license_text = None
    if base == "cold" or includes_p6:
        attribution = "".join(original["cells"][0]["source"]).split("\n\n")[2].split("\nOnly supplied", 1)[0]
        header.append(attribution)
        source.extend((cold, COLD_TANK_SOURCE))
    if base == "hbd":
        header.append("Heat-Balance Dispatch của nmindui, chép từ phiên bản 2 của notebook công khai theo Apache-2.0. "
                      "Các lớp thử nghiệm bổ sung nằm sau lớp gốc. "
                      "[Nguồn HBD](https://www.kaggle.com/code/nmindui/smartbuildingbynmindui) · "
                      "[Giấy phép](https://www.apache.org/licenses/LICENSE-2.0)")
        source.append(inspect.getsource(heat_balance_dispatch))
        license_text = (STARTER / "LICENSE").read_text(encoding="utf-8")
    if includes_p6:
        source.extend((runtime_source(), weight_block()))
    mixins = tuple(dict.fromkeys(ancestor for cls in reference.__bases__ for ancestor in reversed(cls.__mro__)
                                if ancestor.__module__ == policies.__name__))
    if mixins:
        utilities = dict.fromkeys(name for cls in mixins for name in HELPERS.get(cls, ()))
        source.append("\n\n".join(("import math\nimport numpy as np", *(
            inspect.getsource(getattr(policies, name)) for name in utilities), *(inspect.getsource(cls) for cls in mixins))))
    parents = (*[cls.__name__ for cls in reference.__bases__], "smart_buildings_inference_server.Policy")
    if arm == "hbd":
        parents = (reference.__name__, "smart_buildings_inference_server.Policy")
    attributes = ["    pass"]
    if includes_p6:
        attributes = [f"    {'MODELS' if base == 'cold' else 'P6_MODELS'} = OCCUPANCY_MODELS"]
    if "hbdnoocc" in features:
        attributes.append("    OCC_ENABLED = False")
    entry = ("from kaggle_evaluation import smart_buildings_inference_server\n\n"
             f"class SubmissionPolicy({', '.join(parents)}):\n" + "\n".join(attributes) + "\n")
    cells = [dict(cell_type="markdown", metadata={}, source="\n\n".join(header).splitlines(keepends=True)),
             *(code_cell(cell) for cell in (setup, *source, entry, SERVE))]
    if license_text:
        cells.append(dict(cell_type="markdown", metadata={},
                          source=("## Giấy phép Apache 2.0 của mã HBD\n\n```text\n" + license_text + "\n```\n").splitlines(keepends=True)))
    return dict(cells=cells, metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
                nbformat=4, nbformat_minor=4)


def verify(book, reference):
    from smart_buildings import evaluate
    from threadpoolctl import threadpool_limits
    from research.submission.validate_notebook import install_inference_server_stub

    install_inference_server_stub()
    namespace = {}
    code = ["".join(cell["source"]) for cell in book["cells"] if cell["cell_type"] == "code"]
    for source in code[1:-1]:
        exec(compile(source, "<ô notebook năng lượng>", "exec"), namespace)
    _, selection = expanded_episodes()
    sample = max(selection, key=lambda row: row["rooms"])
    with np.load(P2 / sample["path"], allow_pickle=False) as episode, threadpool_limits(1), chdir(STARTER):
        from pathlib import Path

        config = Path(str(episode["config"]))
        observations = episode["observations"]
        env = evaluate.load_hybrid_environment(config)
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        expected_policy = reference(meta, spec)
        notebook_policy = namespace["SubmissionPolicy"](meta, spec)
        for step, obs in enumerate(observations):
            expected = evaluate.validate_action(expected_policy.get_action(obs), spec)
            actual = evaluate.validate_action(notebook_policy.get_action(obs), spec)
            for key, value in expected.items():
                if actual[key].dtype != value.dtype or actual[key].tobytes() != value.tobytes():
                    raise ValueError(f"Lệnh notebook khác ở bước {step + 1}.")
    return dict(rooms=sample["rooms"], steps=len(observations), seed=sample["seed"])


def main():
    decision = read_json(RUN / "final.json")
    arm = decision["selected"]
    final = REPORTS / "final.md"
    text = final.read_text(encoding="utf-8").split("\n## Notebook\n", 1)[0].rstrip()
    if arm == "cold" or not decision["final"]["passed"]:
        note = "Giữ notebook P0 theo kết quả xác nhận 14 cặp phát triển."
    elif arm == "cold-p6":
        note = "Dùng notebook P6 hiện có. Ứng viên trùng cấu hình đã kiểm tra trước đây."
    else:
        reference = policy_type(arm)
        candidate = make_notebook(arm, reference)
        checked = verify(candidate, reference)
        write_atomic(NOTEBOOK, json.dumps(candidate, ensure_ascii=False, indent=1) + "\n")
        digest = file_sha(NOTEBOOK)
        write_json(RUN / "package.json", dict(arm=arm, notebook_sha256=digest, **checked))
        note = (f"Đã đóng gói cục bộ [notebook mới](../../kaggle_submission/{NOTEBOOK.name}). "
                f"Lệnh khớp từng byte qua {checked['steps']} bước trên tòa {checked['rooms']} phòng. SHA-256 `{digest}`.")
    write_atomic(final, text + "\n\n## Notebook\n\n" + note + "\n")
    print(note, flush=True)


if __name__ == "__main__":
    main()
