"""Model refresh exercises local protocol/cache behavior without account or inference calls."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import queue
import subprocess
import sys
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from graphpaper.codex import Codex
from graphpaper.models import Settings
from graphpaper.providers import Clients
from graphpaper.secrets import Vault


CATALOG_RUNTIME = r'''
import json, os, pathlib, sys
home=pathlib.Path(os.environ['CODEX_HOME'])
cache=home/'models_cache.json'
models=json.loads(cache.read_text()) if cache.exists() else json.loads((home/'catalog.test').read_text())
cache.write_text(json.dumps(models))
for line in sys.stdin:
    message=json.loads(line)
    if 'id' not in message: continue
    method=message['method'];params=message.get('params',{})
    with (home/'requests.test').open('a') as log:log.write(json.dumps({'method':method,'params':params})+'\n')
    if method=='account/read':
        result={'account':{'type':'chatgpt','email':'author@example.test','planType':'pro'} if (home/'auth.json').exists() else None}
    elif method=='model/list':
        assert 'forceRefresh' not in params
        start=int(params.get('cursor','0'));end=min(len(models),start+1)
        result={'data':[{'id':m,'model':m,'displayName':m,'supportedReasoningEfforts':[{'reasoningEffort':'low'},{'reasoningEffort':'ultra'}]} for m in models[start:end]],'nextCursor':str(end) if end<len(models) else None}
    else:result={}
    print(json.dumps({'id':message['id'],'result':result}),flush=True)
'''


@pytest.fixture
def catalog_runtime(tmp_path, monkeypatch):
    script=tmp_path/'catalog_runtime.py';script.write_text(CATALOG_RUNTIME,encoding='utf-8')
    original=subprocess.Popen
    def launch(args,*a,**kw):
        if args[0]==str(script.resolve()):args=[sys.executable,str(script),*args[1:]]
        return original(args,*a,**kw)
    monkeypatch.setattr(subprocess,'Popen',launch)
    runtime=Codex(tmp_path,str(script))
    (runtime.home/'auth.json').write_text('synthetic unchanged sign-in marker',encoding='utf-8')
    (runtime.home/'catalog.test').write_text(json.dumps(['gpt-6.1-sol','gpt-6.2-sol','gpt-6.2-astra']),encoding='utf-8')
    yield runtime
    runtime.close()


def test_refresh_replaces_stale_process_and_cache_without_touching_account(catalog_runtime):
    runtime=catalog_runtime
    (runtime.home/'models_cache.json').write_text(json.dumps(['gpt-6.1-sol']),encoding='utf-8')
    before={name:(runtime.home/name).read_bytes() for name in ['auth.json','config.toml']}
    unrelated=runtime.home.parent/'other-codex';unrelated.mkdir()
    (unrelated/'models_cache.json').write_text('other application cache',encoding='utf-8')
    assert [m['id'] for m in runtime.models()]==['gpt-6.1-sol']
    old_process=runtime.proc
    assert [m['id'] for m in runtime.models()]==['gpt-6.1-sol']
    assert runtime.proc is old_process

    rows=runtime.models(refresh=True)
    assert [m['id'] for m in rows]==['gpt-6.1-sol','gpt-6.2-sol','gpt-6.2-astra']
    assert rows[-1]['reasoning_levels']==['low','ultra']
    assert runtime.proc is not old_process and old_process.poll() is not None
    assert runtime.status()['signed_in']
    assert {name:(runtime.home/name).read_bytes() for name in before}==before
    assert (unrelated/'models_cache.json').read_text()=='other application cache'
    calls=[json.loads(line) for line in (runtime.home/'requests.test').read_text().splitlines()]
    assert all(call['method'] in {'initialize','account/read','model/list'} for call in calls)
    assert any(call['params'].get('cursor')=='2' for call in calls)
    assert all('forceRefresh' not in call['params'] for call in calls)


@pytest.mark.parametrize('old_output',['','not valid json\n'])
def test_retired_reader_cannot_fail_new_process_requests(catalog_runtime,old_output):
    runtime=catalog_runtime
    runtime.proc=SimpleNamespace(poll=lambda:0)
    waiter=queue.Queue();runtime.pending[41]=waiter
    runtime.login_error=''
    runtime._read(SimpleNamespace(stdout=io.StringIO(old_output)))
    assert waiter.empty()
    assert runtime.login_error==''


def test_concurrent_refreshes_finish_without_interrupting_each_other(catalog_runtime):
    runtime=catalog_runtime
    runtime.models()
    start=threading.Barrier(2)
    def refresh():
        start.wait(timeout=5)
        return [model['id'] for model in runtime.models(refresh=True)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(refresh) for _ in range(2)]
        assert all(future.result(timeout=15)==['gpt-6.1-sol','gpt-6.2-sol','gpt-6.2-astra'] for future in futures)
    assert runtime.status()['signed_in']


def test_provider_refresh_bypasses_its_cached_catalog(tmp_path,monkeypatch):
    bridge=SimpleNamespace(models=Mock(return_value=[{'id':'gpt-6.2-sol'}]))
    monkeypatch.setattr('graphpaper.codex.get_codex',lambda *args:bridge)
    client=Clients(Settings(provider='codex'),Vault(tmp_path))
    client._model_cache=[{'id':'gpt-6.1-sol'}]
    assert client.discover_models()==[{'id':'gpt-6.1-sol'}]
    bridge.models.assert_not_called()
    assert client.discover_models(refresh=True)==[{'id':'gpt-6.2-sol'}]
    bridge.models.assert_called_once_with(refresh=True)


def test_models_endpoint_forwards_only_explicit_refresh(client,monkeypatch):
    requested=[]
    def discover(self,refresh=False):
        requested.append(refresh)
        return [{'id':'gpt-6.2-sol'}]
    monkeypatch.setattr(Clients,'discover_models',discover)
    assert client.get('/api/models').status_code==200
    assert client.get('/api/models?refresh=true').json()==[{'id':'gpt-6.2-sol'}]
    assert requested==[False,True]
