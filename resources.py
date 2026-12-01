"""Stage the original public table and skill archives with portable filenames."""
from __future__ import annotations

import shutil
import stat
import tempfile
import zipfile
from pathlib import Path

import benchmark as bench
from execution import safe_path


def extract(path, destination, encoding):
    with zipfile.ZipFile(path, metadata_encoding=encoding) as archive:
        for entry in archive.infolist():
            target = safe_path(destination, entry.filename)
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f"Linked archive member: {entry.filename}")
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)


def prepare(out):
    archives = bench.ROOT / "legacy"
    tasks = bench.read(archives / "task.json")
    assets = {asset["path"] for task in tasks for asset in task["data_assets"]}
    skills = {skill for task in tasks for skill in task["skills"]}
    data_zip = archives / "Source_Data.zip"
    skill_zip = archives / "Skill_Pools.zip"
    data_encoding = choose_encoding(data_zip, assets)
    skill_paths = {f"Skill_Pools/domain_special_skills/{skill}/SKILL.md" for skill in skills}
    skill_encoding = choose_encoding(skill_zip, skill_paths)
    out = out.resolve()
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    info = {"profile": "upstream", "data_root": str(out / "data"),
            "skills_root": str(out / "Skill_Pools"), "referenced_assets": len(assets),
            "referenced_domain_skills": len(skills)}
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".skilltab-") as scratch:
        staged = Path(scratch) / "assets"
        data = staged / "data"
        data.mkdir(parents=True)
        extract(data_zip, data, data_encoding)
        extract(skill_zip, staged, skill_encoding)
        for group in ("basic_skills", "domain_special_skills"):
            info[group] = sum((path / "SKILL.md").is_file() for path in (staged / "Skill_Pools" / group).iterdir())
        bench.write(staged / "resources.json", info)
        staged.rename(out)
    return info


def choose_encoding(path, expected):
    for encoding in ("gb18030", "cp437", "utf-8"):
        try:
            with zipfile.ZipFile(path, metadata_encoding=encoding) as source:
                if expected <= set(source.namelist()):
                    return encoding
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Cannot match task paths to archive {path.name}")
