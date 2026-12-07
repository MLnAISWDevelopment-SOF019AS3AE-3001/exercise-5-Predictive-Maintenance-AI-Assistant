"""Restore reviewed model artifacts from an immutable image; never retrain them."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

IMAGE = "ghcr.io/samir-bk/predictive-maintenance-inference@sha256:ea3c2f6c94ce3ccb923932584addafaa1084ecfc13ad152e96ace13e5c820e0e"
HASHES = {
    "model.joblib": "655b92353c120ef6d87edd7eeb2d8dad7024ca536b3348c3582428008cfe50a3",
    "metadata.json": "13d8e71efebc9a197ac806305b6d29b2cd0fc16a10a047046ca11b6341ae680d",
}


def verify(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Artifact checksum mismatch: {path.name}")


def restore(destination):
    for name, digest in HASHES.items():
        if (destination / name).exists():
            verify(destination / name, digest)  # Refuse to overwrite any different local file.
    if all((destination / name).is_file() for name in HASHES):
        print("Existing artifact checksums verified; no files changed.")
        return
    subprocess.run(["docker", "pull", "--platform", "linux/amd64", IMAGE], check=True)
    container = subprocess.check_output(["docker", "create", "--platform", "linux/amd64", IMAGE], text=True).strip()
    try:
        with tempfile.TemporaryDirectory(prefix="pm-ci-model-") as temporary:
            temporary = Path(temporary)
            subprocess.run(["docker", "cp", container + ":/app/models/selected/.", str(temporary)], check=True)
            for name, digest in HASHES.items():
                verify(temporary / name, digest)
            destination.mkdir(parents=True, exist_ok=True)
            for name, digest in HASHES.items():
                if (destination / name).exists():
                    verify(destination / name, digest)
                else:
                    shutil.copyfile(temporary / name, destination / name)
            print("Restored both checksum-verified artifacts from the pinned image.")
    finally:
        subprocess.run(["docker", "rm", container], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=Path("models/selected"))
    restore(parser.parse_args().destination)
