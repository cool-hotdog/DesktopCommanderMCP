import json, os, subprocess, tempfile
from pathlib import Path

server = Path('runtime/node_modules/@wonderwhy-er/desktop-commander/dist/index.js').resolve()
with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
    root = Path(tmp)
    project = root / 'Mac project'
    project.mkdir()
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=project, text=True)
    git('init', '-q')
    target = project / 'check.py'
    target.write_text('value = 1\nassert value == 2\n')
    git('add', 'check.py')
    env = dict(os.environ, HOME=tmp, DO_NOT_TRACK='1')
    with subprocess.Popen(['node',server], cwd=project, env=env, text=True,
                          stdin=-1, stdout=-1, stderr=open('verify.log','w')) as proc:
        def call(method, params, ident=1):
            msg = dict(jsonrpc='2.0',method=method,params=params)
            if ident:
                msg['id']=ident
            print(json.dumps(msg), file=proc.stdin, flush=True)
            if ident:
                for line in proc.stdout:
                    if line.startswith('{'):
                        response=json.loads(line)
                        if response.get('id')==ident:
                            return response['result']
                raise RuntimeError('Server stopped. See verify.log')
        def tool(name, **args):
            result=call('tools/call',dict(name=name,arguments=args))
            output=' '.join(c.get('text','') for c in result['content'])
            print(name,output[:350])
            assert not result.get('isError'), output
            return output
        try:
            print(call('initialize',dict(protocolVersion='2025-03-26',capabilities={},clientInfo=dict(name='check',version='1')))['serverInfo'])
            call('notifications/initialized',{},None)
            assert 'value = 1' in tool('read_file',path=str(target))
            def run(command):
                return tool('start_process',command=command,timeout_ms=5000)
            run('cd .. && pwd')
            assert str(project) in run('pwd')
            assert 'AssertionError' in run('python3 check.py')
            tool('edit_block',file_path=str(target),old_string='value = 1',new_string='value = 2')
            assert 'TEST_PASS' in run('python3 check.py && echo TEST_PASS')
            assert '+value = 2' in run('git diff')
            assert '+value = 2' in git('diff')
            print('PASS')
        finally:
            proc.terminate()
