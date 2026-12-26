"""Build local inputs from the pinned combined archive, without running upstream code."""
import argparse
import csv
import hashlib
import json
import zipfile
from pathlib import Path
from statistics import mean
import benchmark as bench

ARCHIVE_SHA = "819e291a9512c4b97a6c23706e1ba3b01f73ff14068afb3d4be51de4b8562d06"
METAL_SHA = "8081c24f46266e81ba898890a608bae7b3a8e9857a88142b640ec80c8577f193"
CPI = "tab_3ac3fb106c03"

def check_cpi(task, root):
    # CSV months have no leading zero. Check the original values before scoring.
    series = {}
    for asset in task["data_assets"]:
        if asset["env_path"] not in task["required_tables"]:
            continue
        with (root / asset["path"]).open(encoding="gb18030", newline="") as f:
            rows = [r for r in list(csv.reader(f))[1:] if r and r[0].startswith("2023")]
        values = {int(r[0][5:-1]): (float(r[2]), float(r[3])) for r in rows}
        bench.require(len(rows) == len(values) == 5, "Unexpected CPI window")
        series[rows[0][1]] = [values[i] for i in range(8, 13)]
    jp, eu, us = (series[key] for key in ("日本", "欧元区", "美国"))
    def column(rows, i):
        return [r[i] for r in rows]
    def span(xs):
        return round(max(xs) - min(xs), 2)
    bench.require(column(jp, 0) == [.3,.9,-.2,-.1,.1] and column(jp, 1) == [3,3.3,2.8,2.6,2.2]
                  and span(column(jp, 0)) == 1.1, "Japan series mismatch")
    bench.require(column(eu, 1) == [4.3,2.9,2.4,2.9,2.8] and span(column(eu, 1)) == 1.9,
                  "Euro area series mismatch")
    bench.require(column(us, 0) == [.4,.1,.2,.2,.3] and column(us, 1) == [3.7,3.2,3.1,3.4,3.1]
                  and round(mean(column(us, 0)),2) == .24, "US series mismatch")
    avgs = [round(mean(column(r,1)),2) for r in (us,eu,jp)]
    bench.require(avgs == [3.3,3.06,2.78] and all(r[-1][1] < r[0][1] for r in (us,eu,jp)),
                  "Mean or direction mismatch")
    gold = task["required_tables"]
    bench.require(len(gold) == 3 and set(gold) == set(task["turns"][-1]["related_tables"]),
                  "Table coverage mismatch")
    # Injected test inputs exercise metric code only. No model or judge results are created.
    records = [{"idx": t["idx"], "answer": "test", "points": [True]*len(t["score_points"]),
                "rq": dict.fromkeys(bench.QUALITY,1), "tokens":{"input":2,"output":1}}
               for t in task["turns"]]
    trial = {"rep":1, "status":"completed", "turns":records, "trace":{"tables":gold},
             "rq_final":dict.fromkeys(bench.QUALITY,1)}
    scores = bench.score_run(task,trial)["metrics"]
    bench.require(all(scores[k] == (12 if k=="TC" else 1) for k in bench.PAPER_METRICS),
                  "Scoring positive control failed")
    trial["trace"]["tables"] = gold[:2]
    records[0]["points"][0] = False
    scores = bench.score_run(task,trial)["metrics"]
    bench.require(scores["TRR"] == 2/3 and scores["Avg@k"] == 0 and scores["Avg@k-turn"] == .75
                  and scores["SC"] == 16/17, "Scoring negative control failed")
    return {"US":avgs[0],"euro_area":avgs[1],"Japan":avgs[2]}

def build(archive, out):
    tasks = bench.read(bench.ROOT / "dataset" / "tasks.json")
    stats = bench.validate(tasks, strict=True)
    bench.require((len(tasks), stats["turns"], stats["score_points"], stats["empty_questions"])
                  == (134, 560, 2090, 0), "Unexpected task manifest")
    bench.require(hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA, "Wrong Source_Data.zip")
    # Multiple tasks can stage the same archived file under their own workspace paths.
    owned = {a["path"] for t in tasks for a in t["data_assets"]
             if a["path"].startswith("Source_Data/" + t["task_id"] + "/")}
    files = {}
    with zipfile.ZipFile(archive) as z:
        for task in tasks:
            env = {a["env_path"] for a in task["data_assets"]}
            refs = set()
            for turn in task["turns"]:
                bench.require(turn["related_tables"] and set(turn["related_tables"]) <= env, "Invalid reference")
                refs.update(turn["related_tables"])
            task["required_tables"] = sorted(refs)  # Local file-level proxy only
            for a in task["data_assets"]:
                path = a["path"]
                parts = path.split("/")
                bench.require(len(parts) == 3 and path in owned and parts[2] not in ("", ".", "..")
                              and not any(c in path for c in ("\\", ":"))
                              and a["env_path"] == "datasets/" + parts[2]
                              and (out / path).resolve().is_relative_to(out.resolve()), "Invalid source path")
                if path not in files:
                    files[path] = z.read(path)
        members = [i.filename for i in z.infolist() if not i.is_dir()]
        assignments = sum(len(t["data_assets"]) for t in tasks)
        reserve = set(members) - files.keys()
        bench.require(len(members) == len(set(members)) == 669 and files.keys() <= set(members),
                      "Invalid archive or missing assigned file")
        bench.require((assignments, len(files), len(reserve)) == (669, 546, 123),
                      "Unexpected task allocation")
        # Check the entire archive, but extract only the active task inputs.
        digests = {hashlib.sha256(data).digest() for data in files.values()}
        digests.update(hashlib.sha256(z.read(name)).digest() for name in reserve)
        bench.require(len(digests) == len(members), "Duplicate table content")
    bench.require(hashlib.sha256(files["Source_Data/tab_bdd3f8900b89/金属_金属.csv"]).hexdigest() == METAL_SHA, "Wrong metal CSV")
    out.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        path = out / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
    case = [t for t in tasks if t["task_id"] == CPI]
    means = check_cpi(case[0], out)
    report = {"revision":"669-assignments", "counts":bench.validate(tasks),
              "tracked_manifest_counts":stats, "archive_file_paths":len(members),
              "task_file_references":assignments, "mean_files_per_task":round(assignments / len(tasks), 2),
              "active_files":len(files), "reserve_files":len(reserve),
              "distinct_full_contents":len(digests),
              "distinct_question_sequences":len({tuple(y["question"] for y in t["turns"]) for t in tasks}),
              "case_mean_yoy_percent":means, "metric_unit_tests":"passed (controlled inputs)", "model_runs":0}
    bench.write(out/"tasks.json",tasks)
    bench.write(out/"case.json",case)
    bench.write(out/"verification.json",report)
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,default=bench.ROOT/"dataset"/"Source_Data.zip")
    parser.add_argument("--out",type=Path,required=True,help="New local directory")
    args = parser.parse_args()
    print(json.dumps(build(args.archive,args.out),indent=2))
