"""UnityFS AssetBundle access through UnityPy typetrees (Unity 2019.4.27f1, LZ4HC blocks)."""
import UnityPy

class Bundle:
    def __init__(self, path):
        self.path = path
        self.env = UnityPy.load(path)
        self._objs = {}
        for o in self.env.objects:
            if o.type.name == "MonoBehaviour":
                try:
                    name = o.read_typetree()["m_Name"]
                except Exception:
                    continue
                self._objs[name] = o
        self._cache = {}
        self.dirty = set()

    def names(self):
        return list(self._objs)

    def has(self, name):
        return name in self._objs

    def get(self, name):
        if name not in self._cache:
            self._cache[name] = self._objs[name].read_typetree()
        return self._cache[name]

    def mark(self, name):
        self.dirty.add(name)

    def save(self, out_path):
        for name in self.dirty:
            self._objs[name].save_typetree(self._cache[name])
        data = self.env.file.save(packer="lz4")
        with open(out_path, "wb") as f:
            f.write(data)
        return len(data)
