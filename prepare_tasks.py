"""Build local inputs from the two pinned upstream data archives, without running upstream code."""
import argparse
import csv
import hashlib
import json
import zipfile
from pathlib import Path
from statistics import mean
import benchmark as bench

REV = "f34e6f999beab00c046fa072c41b56732450c793"
HASHES = {
    "evaluation.zip": "c78f70da96238b17ec841992e9b4440642c48e20dfbd6999a74d6d14ff9099fd",
    "Source_Data.zip": "ec9b75371dbb9f8b0a6df8b3554e793d110974b09848965fe85c77d387b3f31f",
}
CPI = "tab_3ac3fb106c03"
HOLD = {"tab_bdd3f8900b89": "Missing metal fabrication data (three references)",
        "tab_9f3109c568f4": "Empty second user query in the source"}

def check_cpi(task, root):
    # CSV months have no leading zero. Check the original values before scoring.
    series = {}
    for asset in task["data_assets"]:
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

def build(source, out):
    for name, digest in HASHES.items():
        bench.require(hashlib.sha256((source/name).read_bytes()).hexdigest()==digest,
                      f"Wrong archive: {name}. See README for pinned revision.")
    with zipfile.ZipFile(source/"evaluation.zip") as z:
        raw = json.loads(z.read("task.json"))
    out.mkdir(parents=True,exist_ok=False)
    all_tasks, active, unique = [], [], set()
    with zipfile.ZipFile(source/"Source_Data.zip") as z:
        for x in raw:
            tid = x["task_id"]
            t = {k:x[k] for k in ("task_id","instruction","data_assets")}
            env = {a["env_path"] for a in x["data_assets"]}
            for a in x["data_assets"]:
                path = a["path"]
                dest = (out/path).resolve()
                bench.require(dest.is_relative_to(out.resolve()) and path.startswith(f"Source_Data/{tid}/")
                              and not dest.exists(), "Invalid path or duplicate")
                data = z.read(path)
                unique.add(hashlib.sha256(data).digest())
                dest.parent.mkdir(exist_ok=True,parents=True)
                dest.write_bytes(data)
            t["turns"] = []
            for i, turn in enumerate(x["turns"]):
                item = {"idx":i,"question":turn["question"],"score_points":turn["score_points"]}
                refs = turn["related_tables"]
                if refs and set(refs) <= env:
                    item["related_tables"] = refs
                t["turns"].append(item)
            if tid == CPI:
                t["required_tables"] = sorted(env)
            if tid not in HOLD:
                active.append(t)
            all_tasks.append(t)
    single = [t for t in active if t["task_id"]==CPI]
    stats = bench.validate(all_tasks)
    test = bench.validate(active)
    bench.require((stats["tasks_or_dialogues"],stats["turns"],stats["unique_source_tables"],
                   stats["score_points"],stats["empty_questions"],len(unique)) == (134,560,669,2084,1,335),
                  "Unexpected archive counts")
    bench.require(len(single)==1 and len(active)==132 and test["turns"]==552 and not test["empty_questions"],
                  "Unexpected trial counts")
    means = check_cpi(single[0], out)
    report = {"revision":REV,"sha256":HASHES,"archive":stats,"trial":test,"excluded":HOLD,
              "distinct_file_contents":len(unique),"case_mean_yoy_percent":means,
              "metric_unit_tests":"passed (injected inputs only)","model_runs":0}
    for name, obj in [("tasks",active),("archive_134_not_for_scoring",all_tasks),
                      ("case",single),("verification",report)]:
        bench.write(out/(name+".json"),obj)
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True,help="Directory containing both original ZIP files")
    parser.add_argument("--out",type=Path,required=True,help="New local directory")
    args = parser.parse_args()
    print(json.dumps(build(args.source,args.out),indent=2))
