from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum
import threading, time


@dataclass
class FileInfo:
    source_path:   Path
    output_path:   Path
    is_image:      bool
    original_size: int = 0

    def stat(self):
        try: self.original_size = self.source_path.stat().st_size
        except OSError: self.original_size = 0
        return self


class JobStatus(str, Enum):
    PENDING    = "pending"
    SCANNING   = "scanning"
    PROCESSING = "processing"
    PACKAGING  = "packaging"
    DONE       = "done"
    ERROR      = "error"


@dataclass
class Job:
    job_id:           str
    input_dir:        Path
    output_dir:       Path
    status:           JobStatus = JobStatus.PENDING
    error:            str       = ""
    total_files:      int = 0
    total_images:     int = 0
    processed:        int = 0
    failed:           int = 0
    original_bytes:   int = 0
    compressed_bytes: int = 0
    created_at:       float = field(default_factory=time.time)
    zip_path:         object = None
    _lock:            object = field(default_factory=threading.Lock, repr=False, compare=False)

    def set_status(self, s):
        with self._lock: self.status = s

    def set_totals(self, total_files, total_images):
        with self._lock:
            self.total_files  = total_files
            self.total_images = total_images

    def record_result(self, original, compressed, failed=False):
        with self._lock:
            self.processed        += 1
            self.original_bytes   += original
            self.compressed_bytes += compressed
            if failed: self.failed += 1

    @property
    def saved_bytes(self): return max(0, self.original_bytes - self.compressed_bytes)

    @property
    def saved_pct(self):
        return round(self.saved_bytes / self.original_bytes * 100, 1) if self.original_bytes else 0.0

    @property
    def progress_pct(self):
        return round(self.processed / self.total_images * 100, 1) if self.total_images else 100.0

    def to_dict(self):
        with self._lock:
            return dict(
                job_id=self.job_id, status=self.status.value, error=self.error,
                total_files=self.total_files, total_images=self.total_images,
                processed=self.processed, failed=self.failed,
                original_bytes=self.original_bytes, compressed_bytes=self.compressed_bytes,
                saved_bytes=self.saved_bytes, saved_pct=self.saved_pct,
                progress_pct=self.progress_pct,
                zip_ready=self.zip_path is not None and Path(self.zip_path).exists(),
            )
