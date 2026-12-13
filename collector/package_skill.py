"""Copy the agent skill into the published tree, as files and as one .skill archive.

The archive is byte-for-byte the same for the same files, so the data branch changes only when the skill does.
"""
import pathlib
import shutil
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME = "meshtastic-org-state"
SKIP = {"evals", "__pycache__"}


def skill_files(source):
    """Every file that ships, as sorted paths relative to the skill folder. Test cases stay in the repo."""
    return sorted(p.relative_to(source) for p in source.rglob("*")
                  if p.is_file() and not SKIP & set(p.relative_to(source).parts))


def package(source, out):
    target = out / "skill" / NAME
    if target.exists():
        shutil.rmtree(target)
    (out / "skill").mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out / "skill" / f"{NAME}.skill", "w", zipfile.ZIP_DEFLATED) as archive:
        for rel in skill_files(source):
            data = (source / rel).read_bytes()
            (target / rel).parent.mkdir(parents=True, exist_ok=True)
            (target / rel).write_bytes(data)
            info = zipfile.ZipInfo(f"{NAME}/{rel.as_posix()}", date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if rel.suffix == ".py" else 0o644) << 16
            archive.writestr(info, data)
    return [rel.as_posix() for rel in skill_files(source)]


if __name__ == "__main__":
    out_dir = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "out")
    print("\n".join(package(ROOT / "skills" / NAME, out_dir)))
