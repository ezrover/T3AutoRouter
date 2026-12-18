import os


class UnsafePathError(ValueError):
    """Raised when a name would escape the store root."""


class FileStore:
    def __init__(self, root):
        self.root = root
        os.makedirs(root, exist_ok=True)

    def _path(self, name):
        return os.path.join(self.root, name)

    def read(self, name):
        with open(self._path(name), "rb") as f:
            return f.read()

    def write(self, name, data):
        path = self._path(name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def delete(self, name):
        os.remove(self._path(name))

    def list(self):
        out = []
        for base, _dirs, files in os.walk(self.root):
            for fn in files:
                rel = os.path.relpath(os.path.join(base, fn), self.root)
                out.append(rel.replace(os.sep, "/"))
        return sorted(out)
