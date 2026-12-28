"""Sign a checked, unsigned APK. This process never executes Gradle."""
import argparse
import hashlib
import os
import re
import sys
import tempfile
from pathlib import Path

from android import REPORTS, ROOT, apk_in, coordinates, inspect, require, run, tool


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def required(name):
    require(os.getenv(name), f'Missing {name}. See docs/RELEASING.md.')
    return os.environ[name]


def validate_tag(tag, version):
    require(tag == 'v' + version and re.fullmatch(r'v\d+(?:\.\d+)+(?:[.-][a-zA-Z0-9.-]+)?', tag),
            f'Expected release tag v{version}')
    commit = run('git', 'rev-parse', 'HEAD').strip()
    require(run('git', 'rev-parse', '--verify', 'refs/tags/' + tag + '^{commit}').strip() == commit,
            'Tag does not point at HEAD')
    require(not run('git', 'status', '--porcelain', '--untracked-files=normal').strip(), 'Use a clean tagged checkout')
    return commit


def verify_signer(report, expected):
    # Build Tools 37 identifies signers by signature scheme. Older tools number them.
    certs = re.findall(r'^(?:V[\d.]+ Signer:|Signer #\d+) certificate SHA-256 digest: ([a-fA-F0-9]{64})$',
                       report, re.M)
    require('Number of signers: 1' in report.splitlines() and {c.lower() for c in certs} == {expected},
            'Unexpected signing certificate')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', required=True)
    parser.add_argument('--apk', type=Path, help='Unsigned build artifact from the verification job')
    parser.add_argument('--sha256', help='Expected unsigned digest from the verification job')
    parser.add_argument('--publish', action='store_true', help='Create a GitHub release using gh')
    args = parser.parse_args()
    package, namespace, version, code = coordinates()
    commit = validate_tag(args.tag, version)
    if args.apk:
        require(args.sha256, 'Supply the SHA-256 digest for the build artifact')
        source, expected = args.apk, args.sha256
    else:
        source = apk_in('release')
        stamp = (REPORTS / 'checked-apk.txt').read_text().split()
        require(len(stamp) == 2 and stamp[0] == commit, 'Run check-release.sh at this commit')
        expected = stamp[1]
    for key in ('KEYSTORE_PASSWORD', 'KEY_PASSWORD'):
        required(key)
    expected_cert = required('SIGNER_SHA256').replace(':', '').lower()
    path = Path(required('KEYSTORE_FILE')).resolve()
    require(path.is_file() and ROOT not in path.parents, 'Store the keystore outside the checkout')
    out = ROOT / 'build/signed'
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        unsigned = Path(tmp) / 'input.apk'
        unsigned.write_bytes(source.read_bytes())
        require(sha(unsigned) == expected, 'Unsigned APK checksum mismatch')
        badging, _ = inspect(unsigned, package)
        require(f"versionCode='{code}'" in badging and f"versionName='{version}'" in badging and
                f"launchable-activity: name='{namespace}.MainActivity'" in badging
                and 'application-debuggable' not in badging, 'Wrong release artifact')
        signed = Path(tmp) / f'{package}-{version}.apk'
        run(tool('apksigner'), 'sign', '--ks', path, '--ks-key-alias', required('KEY_ALIAS'),
            '--ks-pass', 'env:KEYSTORE_PASSWORD', '--key-pass', 'env:KEY_PASSWORD', '--out', signed, unsigned)
        report = run(tool('apksigner'), 'verify', '--verbose', '--print-certs', signed)
        verify_signer(report, expected_cert)
        require(inspect(signed, package)[0] == badging, 'APK metadata changed during signing')
        artifact = signed.replace(out / signed.name)
        checksum = out / (artifact.name + '.sha256')
        checksum.write_text(f'{sha(artifact)}  {artifact.name}\n')
    print('Verified', artifact, 'at', commit)
    if args.publish:
        remote = run('gh', 'repo', 'view', '--json', 'nameWithOwner', '--jq', '.nameWithOwner').strip()
        require(run('gh', 'api', f'repos/{remote}/commits/{args.tag}', '--jq', '.sha').strip() == commit,
                'GitHub tag does not point at the verified commit')
        run('gh', 'release', 'create', args.tag, '--verify-tag', '--generate-notes', artifact, checksum,
            '--repo', remote, capture=False, timeout=300)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
