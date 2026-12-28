"""Keep fixture Git commands, including those called by release helpers, inside the test checkout."""
import os
from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def isolated_git():
    # Hooks can export absolute worktree, index, object and config paths that override cwd.
    env = {name: value for name, value in os.environ.items() if not name.startswith('GIT_')}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
    with patch.dict(os.environ, env, clear=True):
        yield
