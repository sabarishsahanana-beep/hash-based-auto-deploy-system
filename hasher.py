import os
import hashlib

IGNORE_NAMES = {".DS_Store", "__MACOSX"}

def compute_folder_hash(folder_path):
    sha256 = hashlib.sha256()
    file_paths = []

    for root, dirs, files in os.walk(folder_path):
        dirs[:] = sorted(d for d in dirs if d not in IGNORE_NAMES)
        for f in files:
            if f in IGNORE_NAMES:
                continue
            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, folder_path).replace("\\", "/")
            file_paths.append((rel_path, full_path))

    file_paths.sort(key=lambda x: x[0])

    for rel_path, full_path in file_paths:
        sha256.update(rel_path.encode("utf-8"))
        with open(full_path, "rb") as fp:
            for chunk in iter(lambda: fp.read(8192), b""):
                sha256.update(chunk)

    return sha256.hexdigest()
