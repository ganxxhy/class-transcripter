"""Collect installed Python distribution license metadata and recorded notices for review.

This describes the build environment, not the contents or licensing status of a binary.
"""
import argparse
import hashlib
from importlib import metadata
import json
from pathlib import Path, PurePosixPath
import platform
import re
import zipfile


def license_path(value):
    """Accept only notice-like files recorded inside a distribution's metadata."""
    name = str(value)
    path = PurePosixPath(name)
    if (path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name
            or len(path.parts) < 2 or not path.parts[0].endswith('.dist-info')):
        return False
    return ('licenses' in path.parts[1:-1] or
            path.name.lower().startswith(('license', 'licence', 'copying', 'notice', 'copyright')))


def collect(destination, distributions=None):
    """Create an evidence ZIP with relative paths, hashes and unmodified notice bytes."""
    distributions = metadata.distributions() if distributions is None else distributions
    entries = []
    ordered = sorted(distributions, key=lambda d: (d.metadata.get('Name', '').lower(), d.version or ''))
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for index, dist in enumerate(ordered, 1):
            info = dist.metadata
            name = info.get('Name', '')
            version = dist.version or ''
            prefix = f"notices/{index:04d}-{re.sub(r'[^A-Za-z0-9._-]', '_', name)}"
            record = {'name': name, 'version': version,
                      'license_expression': info.get('License-Expression'),
                      'license_legacy': info.get('License'),
                      'license_classifiers': [v for v in info.get_all('Classifier', []) if v.startswith('License ::')],
                      'declared_license_files': info.get_all('License-File', []),
                      'notices': [], 'unreadable_notices': [], 'missing_declared_license_files': []}
            for entry in sorted(set(dist.files or []), key=str):
                if not license_path(entry):
                    continue
                path = PurePosixPath(str(entry))
                try:
                    actual = Path(dist.locate_file(entry))
                    base = Path(dist.locate_file(path.parts[0])).resolve()
                    if not actual.resolve().is_relative_to(base) or not actual.is_file():
                        raise OSError('Notice outside metadata directory or not a regular file')
                    content = actual.read_bytes()
                except OSError:
                    record['unreadable_notices'].append(str(path))
                    continue
                relative = f'{prefix}/{path.as_posix()}'
                archive.writestr(relative, content)
                record['notices'].append({'path': relative, 'sha256': hashlib.sha256(content).hexdigest()})
            # Some metadata implementations omit missing RECORD entries from files.
            found = {item['path'].split('.dist-info/', 1)[-1] for item in record['notices']}
            record['missing_declared_license_files'] = [name for name in record['declared_license_files']
                if name not in found and f'licenses/{name}' not in found]
            entries.append(record)
        manifest = {'schema': 1, 'scope': 'installed Python build environment; not a binary SBOM or license approval',
                    'python': platform.python_version(), 'platform': platform.system(),
                    'distributions': entries}
        archive.writestr('inventory.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='New ZIP file (will not overwrite an existing one)')
    args = parser.parse_args()
    result = collect(args.destination)
    print(f"License evidence: {len(result['distributions'])} installed distributions; {args.destination}")


if __name__ == '__main__':
    main()
