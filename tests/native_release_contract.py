"""Verify only source selection; never stage or publish a real runtime."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import tempfile

path = Path(__file__).resolve().parents[1] / 'deploy/native/grok2api-native-release'
loader = importlib.machinery.SourceFileLoader('native_release_contract', str(path))
spec = importlib.util.spec_from_loader(loader.name, loader)
module = importlib.util.module_from_spec(spec)
loader.exec_module(module)
sha = 'a' * 40
for event, ref, repository, valid in [
    ('push', 'refs/heads/mine', module.REPO, True),
    ('workflow_dispatch', 'refs/heads/mine', module.REPO, True),
    ('pull_request', 'refs/heads/mine', module.REPO, False),
    ('workflow_dispatch', 'refs/heads/other', module.REPO, False),
    ('push', 'refs/heads/mine', 'other/repo', False),
]:
    evidence = {'source': {'sha':sha, 'event':event, 'ref':ref, 'repository':repository,
        'workflow_path':'.github/workflows/mine-image.yml'}, 'builder':{'sha':sha}, 'artifacts':[]}
    def command(*args):
        assert '--event' not in args
        assert args[args.index('--request') + 1] == 'request-original'
        return json.dumps(evidence).encode()
    module.command = command
    try:
        with tempfile.TemporaryDirectory() as work:
            module.verified_archive('request-original', sha, Path(work))
    except ValueError as exc:
        assert valid and 'not enough values' in str(exc), exc
    except RuntimeError as exc:
        assert not valid and str(exc) == 'Unexpected release source', exc
    else:
        raise AssertionError('Missing artifact unexpectedly accepted')
print('5 native release source scenarios passed')
