"""Fetch the pinned public previews for the review kit (authenticated gh CLI)."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

from build_showcase import SPEC, TEMPLATES, digest, verified

REPO = "repos/Abolfazlrwm/Nasim"


def download(output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"Choose a new input directory: {output}")
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    groups: dict[int, list[dict[str, str]]] = defaultdict(list)
    for record in spec["packages"]:
        groups[int(record["githubArtifact"])].append(record)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        inputs = Path(scratch) / "inputs"
        inputs.mkdir()
        for artifact_id, records in groups.items():
            route = f"{REPO}/actions/artifacts/{artifact_id}"
            metadata = json.loads(subprocess.check_output(["gh", "api", route], timeout=60))
            source = metadata["workflow_run"]
            if (
                str(source["id"]) != spec["buildRun"]
                or source["head_sha"] != spec["buildRevision"]
                or metadata["expired"]
            ):
                raise ValueError("Artifact does not belong to the retained preview build")
            archive = Path(scratch) / f"{artifact_id}.zip"
            with archive.open("xb") as sink:
                subprocess.run(["gh", "api", route + "/zip"], stdout=sink, check=True, timeout=600)
            if "sha256:" + digest(archive) != metadata["digest"]:
                raise ValueError("GitHub artifact digest mismatch")
            for record in records:
                name = record["file"]
                if Path(name).name != name or "/" in name or "\\" in name:
                    raise ValueError("Invalid output filename")
                if record["key"] in {"web", "extension", "windows"}:
                    shutil.copyfile(archive, inputs / name)
                else:
                    with zipfile.ZipFile(archive) as bundle:
                        candidates = [
                            p
                            for p in bundle.namelist()
                            if p.rsplit("/", 1)[-1] == name
                            or (record["key"] == "android" and p.endswith(".apk"))
                        ]
                        (entry,) = candidates
                        with bundle.open(entry) as src, (inputs / name).open("xb") as dest:
                            shutil.copyfileobj(src, dest)
                verified(inputs, record)
        snapshot = spec["screenshot"]
        shutil.copyfile(TEMPLATES / "preview.png", inputs / snapshot["file"])
        verified(inputs, snapshot)
        inputs.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    download(parser.parse_args().output)
