"""Select a local JDK for this process and its children only."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def candidates():
    for variable in ('JAVA_HOME', 'JAVA_HOME_21_X64', 'JAVA_HOME_21_ARM64', 'JDK_21'):
        if os.getenv(variable):
            yield Path(os.environ[variable])
    if java := shutil.which('java'):
        yield Path(java).resolve().parents[1]
    if sys.platform == 'darwin':
        helper = subprocess.run(['/usr/libexec/java_home', '-F', '-v', '21'], capture_output=True, text=True)
        if helper.returncode == 0:
            yield Path(helper.stdout.strip())
        for root in ('/opt/homebrew', '/usr/local'):
            yield Path(root, 'opt/openjdk@21/libexec/openjdk.jdk/Contents/Home')
    for root in (Path('/usr/lib/jvm'), Path.home() / '.sdkman/candidates/java',
                 Path.home() / '.gradle/jdks', Path.home() / '.jdks', Path('/opt/java')):
        yield from sorted(root.glob('*'))


def select_jdk():
    for home in candidates():
        if not all(os.access(home / 'bin' / command, os.X_OK) for command in ('java', 'javac')):
            continue
        try:
            result = subprocess.run([home / 'bin/java', '-version'], stderr=subprocess.STDOUT,
                                    stdout=subprocess.PIPE, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0 and re.search(r'version "21[."]', result.stdout):
            return home.absolute()
    raise ValueError('Install JDK 21 or set JAVA_HOME to its directory.')


if __name__ == '__main__':
    try:
        print(select_jdk())
    except ValueError as error:
        sys.exit(str(error))
