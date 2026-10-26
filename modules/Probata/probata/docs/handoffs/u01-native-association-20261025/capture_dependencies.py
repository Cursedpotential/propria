"""Read installed dependency bytes and loaded module bytes without changing the environment."""
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path


def capture(destination):
    files = {}
    distributions = []
    for distribution in importlib.metadata.distributions():
        paths = []
        for entry in distribution.files or ():
            path = Path(distribution.locate_file(entry)).resolve()
            if path.is_file() and path.suffix != '.pyc':
                name = str(path)
                paths.append(name)
                if name not in files:
                    data = path.read_bytes()
                    files[name] = {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
        distributions.append({'name': distribution.metadata['Name'], 'version': distribution.version, 'files': sorted(paths)})
    loaded = {}
    for module in tuple(sys.modules.values()):
        name = getattr(module, '__file__', None)
        if name and Path(name).is_file():
            path = Path(name).resolve()
            data = path.read_bytes()
            loaded[str(path)] = {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    executable = Path(sys.executable).resolve()
    result = {'python': sys.version, 'executable': str(executable), 'executable_sha256': hashlib.sha256(executable.read_bytes()).hexdigest(), 'distributions': sorted(distributions, key=lambda d: d['name'].lower()), 'installed_files': files, 'loaded_module_files': loaded, 'scope': 'Installed distribution bytes plus modules loaded in this process; not a claim every installed file executed.'}
    Path(destination).write_text(json.dumps(result, indent=2))
    print(json.dumps({'dependency_receipt': destination, 'distributions': len(distributions), 'installed_files': len(files), 'loaded_module_files': len(loaded)}))


if __name__ == '__main__':
    capture(sys.argv[1])
