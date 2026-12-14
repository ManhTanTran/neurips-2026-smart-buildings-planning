import nbformat, sys
from pathlib import Path

output = Path(__file__).resolve().parents[2] / "experiments/sim_search"
NEW = '''import sys, os
from pathlib import Path

def _find_data_root():
    """Tìm thư mục dữ liệu cuộc thi trong /kaggle/input (mọi kiểu đường dẫn Kaggle gắn vào)."""
    fixed = [Path('/kaggle/input/competitions/neurips-2026-smart-buildings'),
             Path('/kaggle/input/neurips-2026-smart-buildings')]
    for p in fixed:
        if (p / 'smart_buildings').exists() and (p / 'kaggle_evaluation').exists():
            return p
    base = Path('/kaggle/input')
    if base.exists():
        for root, dirs, _ in os.walk(base):
            depth = len(Path(root).relative_to(base).parts)
            if 'smart_buildings' in dirs and 'kaggle_evaluation' in dirs:
                return Path(root)
            if depth >= 4:
                dirs[:] = []
    return None

DATA_ROOT = _find_data_root()
if DATA_ROOT is None:
    found = sorted(str(p) for p in Path('/kaggle/input').glob('*/*')) if Path('/kaggle/input').exists() else []
    raise FileNotFoundError('Chưa gắn dữ liệu cuộc thi: bấm "+ Add Input" > Competitions > '
                            'neurips-2026-smart-buildings. Đang có trong /kaggle/input: ' + str(found[:20]))
print('DATA_ROOT =', DATA_ROOT)
sys.path.insert(0, str(DATA_ROOT))
sys.path.insert(0, str(DATA_ROOT/'kaggle_evaluation'))'''
for f in sys.argv[1:]:
    nb = nbformat.read(f, 4)
    c = [c for c in nb.cells if c.cell_type == 'code' and "candidates = [Path('/kaggle/input" in c.source]
    assert len(c) == 1, f
    c[0].source = NEW
    nbformat.validate(nb)
    output.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, output / Path(f).name)
    print("Đã tạo bản sao", output / Path(f).name)
