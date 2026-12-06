from os import fsync, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

from app.camera.source import jpeg_size


class SnapshotStore:
    def __init__(self, storage_dir: Path) -> None:
        self.root = storage_dir.resolve() / "snapshots"

    @staticmethod
    def relative_path(event_id: UUID) -> str:
        if not isinstance(event_id, UUID):
            raise ValueError("Snapshot requires a UUID")
        return f"snapshots/{event_id}.jpg"

    def _path(self, event_id: UUID, relative: str) -> Path:
        if relative != self.relative_path(event_id):
            raise ValueError("Snapshot path does not match its event UUID")
        path = self.root / f"{event_id}.jpg"
        if path.resolve() != path:
            raise ValueError("Snapshot redirects outside its expected path")
        return path

    def save(self, event_id: UUID, jpeg: bytes) -> str:
        jpeg_size(jpeg)
        relative = self.relative_path(event_id)
        destination = self._path(event_id, relative)
        self.root.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            raise FileExistsError("Event snapshot already exists")
        temporary = None
        try:
            with NamedTemporaryFile(dir=self.root, prefix=f".{event_id}.", suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(jpeg)
                stream.flush()
                fsync(stream.fileno())
            replace(temporary, destination)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return relative

    def read(self, event_id: UUID, relative: str) -> bytes:
        return self._path(event_id, relative).read_bytes()

    def discard(self, event_id: UUID, relative: str) -> None:
        self._path(event_id, relative).unlink(missing_ok=True)
