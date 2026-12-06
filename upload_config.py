import os
import time
from uuid import uuid4
from werkzeug.utils import secure_filename

UPLOAD_FOLDER = os.path.join("static", "admin", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "svg"}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def ensure_upload_folder(upload_folder: str = UPLOAD_FOLDER) -> str:
    os.makedirs(upload_folder, exist_ok=True)
    return upload_folder


def build_unique_filename(filename: str) -> str:
    safe_name = secure_filename(filename)
    if "." in safe_name:
        base_name, ext = safe_name.rsplit(".", 1)
    else:
        base_name, ext = safe_name, "png"
    base_name = base_name or "file"
    return f"{int(time.time())}_{uuid4().hex[:6]}_{base_name}.{ext.lower()}"


def save_uploaded_file(file_storage, upload_folder: str = UPLOAD_FOLDER):
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None
    if not allowed_file(file_storage.filename):
        return None
    ensure_upload_folder(upload_folder)
    unique_name = build_unique_filename(file_storage.filename)
    dest_path = os.path.join(upload_folder, unique_name)
    file_storage.save(dest_path)
    return unique_name


def save_multiple_uploaded_files(file_list, upload_folder: str = UPLOAD_FOLDER):
    saved = []
    if not file_list:
        return saved
    for f in file_list:
        saved_name = save_uploaded_file(f, upload_folder=upload_folder)
        if saved_name:
            saved.append(saved_name)
    return saved


def delete_uploaded_file(filename: str, upload_folder: str = UPLOAD_FOLDER) -> None:
    if not filename or filename == "no-profile.png":
        return
    if filename.startswith(("http://", "https://", "data:", "/static/", "/")):
        return
    file_path = os.path.join(upload_folder, filename)
    if os.path.isfile(file_path):
        try:
            os.remove(file_path)
        except OSError:
            pass
