"""Optional post-submission data helper. From the repository root:
python dataset/fetch_tables.py --out runs/inputs

Use only where the upstream source terms permit access. The files may contain
personal data. Do not publish the downloaded workspace. No credentials needed.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from urllib.request import urlopen
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import prepare_tasks as loader

SOURCES = (
    ("Source_Data.zip", "zzdcn/SkillTab-Bench/f34e6f999beab00c046fa072c41b56732450c793/Source_Data.zip",
     loader.ARCHIVE_SHA),
    ("metal.csv", "201983290498/TableAgentBench/f70f134f63e4a7b0c4d15b2540953b5e95388586/dataset/tables/chinese_table/金属/金属_金属.csv",
     loader.METAL_SHA),
)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT/"runs"/"inputs")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output directory.")
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        for name, path, expected in SOURCES:
            url = "https://raw.githubusercontent.com/" + quote(path)
            with urlopen(url, timeout=60) as response:
                content = response.read(8 * 1024 * 1024)
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError(f"Unexpected bytes for {name}. Check the pinned upstream file.")
            (tmp/name).write_bytes(content)
        result = loader.build(tmp/"Source_Data.zip", tmp/"metal.csv", args.out)
    print(json.dumps(result, indent=2))
    print(f"Use --tasks {args.out}/tasks.json --data-root {args.out}")

if __name__ == "__main__":
    main()
