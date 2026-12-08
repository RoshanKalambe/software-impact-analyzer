import os
import zipfile
from pathlib import Path, PurePosixPath


UPLOAD_DIR = Path("uploads")

MAX_ZIP_SIZE = 50 * 1024 * 1024  # 50 MB
MAX_EXTRACTED_SIZE = 200 * 1024 * 1024  # 200 MB
MAX_FILES = 5000


def process_project_zip(file, project_id):

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    project_dir = UPLOAD_DIR / f"project_{project_id}"

    # Check uploaded file size
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)

    if file_size > MAX_ZIP_SIZE:
        raise ValueError("ZIP file exceeds the 50 MB limit.")

    if file_size == 0:
        raise ValueError("Uploaded ZIP file is empty.")

    # Validate ZIP archive
    if not zipfile.is_zipfile(file):
        raise ValueError("Invalid ZIP file.")

    file.seek(0)

    python_files = []

    try:
        with zipfile.ZipFile(file, "r") as archive:

            entries = archive.infolist()

            if len(entries) > MAX_FILES:
                raise ValueError("ZIP contains too many files.")

            total_size = sum(entry.file_size for entry in entries)

            if total_size > MAX_EXTRACTED_SIZE:
                raise ValueError("Extracted project exceeds 200 MB.")

            # Validate archive entries before extraction
            for entry in entries:

                normalized_name = entry.filename.replace("\\", "/")
                member_path = PurePosixPath(normalized_name)

                if (
                    member_path.is_absolute()
                    or ".." in member_path.parts
                    or (member_path.parts and ":" in member_path.parts[0])
                ):
                    raise ValueError("ZIP contains an unsafe file path.")

                if entry.flag_bits & 0x1:
                    raise ValueError("Encrypted ZIP files are not supported.")

                # Reject symbolic links
                if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError("Symbolic links are not supported.")

                if not entry.is_dir() and entry.file_size > 50 * 1024 * 1024:
                    raise ValueError("An individual file exceeds the size limit.")

                if entry.compress_size > 0:
                    ratio = entry.file_size / entry.compress_size

                    if ratio > 100:
                        raise ValueError("ZIP contains a suspicious compression ratio.")

            # Extract only after validation
            project_dir.mkdir(parents=True, exist_ok=True)

            for entry in entries:

                destination = (project_dir / entry.filename).resolve()

                if not destination.is_relative_to(project_dir.resolve()):
                    raise ValueError("Unsafe extraction path detected.")

                if entry.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue

                destination.parent.mkdir(parents=True, exist_ok=True)

                with archive.open(entry) as source:
                    with open(destination, "wb") as target:
                        while True:
                            chunk = source.read(1024 * 1024)

                            if not chunk:
                                break

                            target.write(chunk)

                if destination.suffix.lower() == ".py":
                    python_files.append(
                        str(destination.relative_to(project_dir.resolve()))
                    )

    except zipfile.BadZipFile:
        raise ValueError("The uploaded ZIP archive is corrupted.")

    return {
        "project_path": str(project_dir),
        "python_files": python_files,
        "total_python_files": len(python_files),
        "total_files": len(entries)
    }
