"""The public runtime must be available and ship its complete licence set."""
import base64
import builtins
import hashlib
import importlib.metadata as md
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from graphpaper import graphify_worker
from scripts import prepare_graphify


def test_runtime_probe_requires_yaml_without_importing_graphify(monkeypatch):
    requested = []
    original_import = builtins.__import__

    def offline_import(name, *args, **kwargs):
        assert name.split('.')[0] not in {'graphify', 'tiktoken'}, 'Availability probes must remain offline'
        return original_import(name, *args, **kwargs)

    def version(name):
        requested.append(name)
        if name == 'pyyaml':
            raise md.PackageNotFoundError(name)
        return graphify_worker.PINNED_VERSION if name == 'graphifyy' else '1.0'

    monkeypatch.setattr(graphify_worker.importlib.metadata, 'version', version)
    monkeypatch.setattr(builtins, '__import__', offline_import)
    result = graphify_worker.probe()
    assert not result['available']
    assert result['missing'] == ['pyyaml']
    assert 'pyyaml' in requested


def _distribution(root, name, version, files):
    entries = []
    for relative, content in files.items():
        entry = md.PackagePath(relative)
        entry.hash = SimpleNamespace(mode='sha256', value=base64.urlsafe_b64encode(
            hashlib.sha256(content).digest()).decode().rstrip('='))
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        entries.append(entry)
    return SimpleNamespace(metadata={'Name': name}, version=version, files=entries,
                           locate_file=lambda entry: root / str(entry))


def _prepare_fixture(monkeypatch, tmp_path, missing=None):
    licence_text = {
        'LICENSE': b'Apache License\nVersion 2.0\n',
        'LICENSE-MIT': b'MIT License\n',
        'NOTICE': b'Upstream notices\n',
    }
    distributions = {
        'graphifyy': _distribution(tmp_path / 'installed', 'graphifyy',
            graphify_worker.PINNED_VERSION, {
                f'graphifyy.dist-info/licenses/{name}': content
                for name, content in licence_text.items() if name != missing
            }),
    }
    for name in ('openai', 'tiktoken'):
        distributions[name] = _distribution(tmp_path / 'installed', name, '1.0', {
            f'{name}.dist-info/licenses/LICENSE': b'Synthetic dependency licence\n'
        })
    monkeypatch.setattr(prepare_graphify, 'ROOT', tmp_path)
    monkeypatch.setattr(prepare_graphify, 'probe', lambda: {'available': True})
    monkeypatch.setattr(prepare_graphify.md, 'distribution', distributions.__getitem__)
    monkeypatch.setattr(prepare_graphify.md, 'distributions', lambda: list(distributions.values()))
    monkeypatch.setitem(sys.modules, 'tiktoken', SimpleNamespace(
        get_encoding=lambda name: SimpleNamespace(encode=lambda text: [1])))
    # The preparer changes this for the tokenizer; restore it after the test.
    monkeypatch.setenv('TIKTOKEN_CACHE_DIR', str(tmp_path / 'original-cache'))
    return licence_text


@pytest.mark.parametrize('missing', ['LICENSE', 'LICENSE-MIT', 'NOTICE'])
def test_package_preparation_rejects_each_missing_upstream_licence(monkeypatch, tmp_path, missing):
    _prepare_fixture(monkeypatch, tmp_path, missing)
    with pytest.raises(SystemExit, match=missing):
        prepare_graphify.main()
    assert not (tmp_path / 'vendor/graphify-runtime.json').exists()


def test_package_preparation_copies_and_records_all_upstream_licences(monkeypatch, tmp_path):
    expected = _prepare_fixture(monkeypatch, tmp_path)
    prepare_graphify.main()
    vendor = tmp_path / 'vendor'
    report = json.loads((vendor / 'graphify-runtime.json').read_text(encoding='utf-8'))
    graphify = next(item for item in report['distributions'] if item['name'] == 'graphifyy')
    assert graphify['version'] == graphify_worker.PINNED_VERSION
    assert {Path(item['file']).name for item in graphify['licenses']} == set(expected)
    for item in graphify['licenses']:
        content = (vendor / item['file']).read_bytes()
        assert content == expected[Path(item['file']).name]
        assert item['sha256'] == hashlib.sha256(content).hexdigest()


def test_package_preparation_rejects_modified_installed_files(monkeypatch, tmp_path):
    _prepare_fixture(monkeypatch, tmp_path)
    (tmp_path / 'installed/graphifyy.dist-info/licenses/NOTICE').write_bytes(b'Modified notice')
    with pytest.raises(SystemExit, match='distribution RECORD'):
        prepare_graphify.main()
    assert not (tmp_path / 'vendor/graphify-runtime.json').exists()
