"""Record the exact artifact bytes and checked-out source for test distribution."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def write_manifest(artifact, *, source, run_id, run_attempt):
    artifact = Path(artifact)
    if not artifact.is_file() or artifact.stat().st_size == 0:
        raise ValueError(f"Missing or empty artifact: {artifact}")
    with artifact.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    record = {'schema': 1, 'file': artifact.name, 'sha256': digest,
              'size': artifact.stat().st_size, 'source_commit': source,
              'run_id': str(run_id), 'run_attempt': str(run_attempt)}
    destination = artifact.with_name(artifact.name + '.build.json')
    destination.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    return destination


def verify_manifest(artifact, *, source, run_id, run_attempt, allow_earlier_attempt=False):
    artifact = Path(artifact)
    record = json.loads(artifact.with_name(artifact.name + '.build.json').read_text(encoding='utf-8'))
    with artifact.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    attempt = str(run_attempt)
    if allow_earlier_attempt:
        recorded = record.get('run_attempt')
        if (isinstance(recorded, str) and recorded.isascii() and recorded.isdecimal()
                and 0 < int(recorded) <= int(run_attempt)):
            attempt = recorded
    expected = {'schema': 1, 'file': artifact.name, 'sha256': digest,
                'size': artifact.stat().st_size, 'source_commit': source,
                'run_id': str(run_id), 'run_attempt': attempt}
    if not expected['size'] or record != expected:
        raise ValueError(f'Artifact manifest mismatch: {artifact.name}')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--allow-earlier-attempt', action='store_true',
                        help='For a retried release job, accept artifacts from earlier attempts of this same run.')
    parser.add_argument('--expected-source', required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--run-attempt', required=True)
    args = parser.parse_args()
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    if source != args.expected_source:
        sys.exit('Build source does not match the requested commit')
    if args.allow_earlier_attempt and not args.verify:
        parser.error("--allow-earlier-attempt requires --verify")
    kwargs = dict(source=source, run_id=args.run_id, run_attempt=args.run_attempt)
    if args.verify:
        print(verify_manifest(args.artifact, **kwargs, allow_earlier_attempt=args.allow_earlier_attempt))
    else:
        print(write_manifest(args.artifact, **kwargs))


if __name__ == '__main__':
    main()
