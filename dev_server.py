"""Standard-library UI development server. Binds to loopback only."""
import argparse
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
from threading import RLock
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
SCENARIOS = ('running', 'ready', 'idle', 'starting', 'waiting', 'fault', 'incomplete', 'completed', 'stopped', 'disconnected')
API_PATHS = {'/health', '/api/state', '/api/timeline', '/api/start', '/api/stop', '/api/view', '/api/sensor', '/api/command', '/image'}


class Preview:
    def __init__(self, scenario):
        self.fixture = json.loads((ROOT/'fixtures/state.json').read_text(encoding='utf-8'))
        self.scenario = scenario
        self.orders = {}
        self.lock = RLock()

    def state(self, query):
        with self.lock:
            value = deepcopy(self.fixture)
            scenario = self.scenario
            value['phase'] = 'running' if scenario in ('waiting', 'fault') else scenario
            if scenario == 'disconnected':
                raise ValueError('Mock: connection unavailable')
            value['worker_alive'] = scenario in ('running', 'waiting', 'fault', 'ready', 'starting')
            value['viewer_available'] = value['worker_alive'] and scenario != 'starting'
            if scenario in ('idle', 'starting'):
                value.update(frame=None, images={}, actors={}, duration=0)
            elif scenario == 'ready':
                value['frame']['sim_time'] = 0.
            elif scenario == 'waiting':
                value['actors']['G1'].update(pending=True)
                value['actors']['G1']['cooperation']['phase'] = 'awaiting_model'
            elif scenario == 'fault':
                value['actors']['G1']['error'] = 'Mock：模型请求超时'
                value['actors']['G1']['action']['status'] = 'failed'
            elif scenario == 'incomplete':
                value['summary'] = {'completed': False, 'vision': {'phase': 'failed', 'error': 'Mock：视觉判定未完成'}}
            elif scenario == 'completed':
                value['summary'] = {'completed': True, 'model_live_verified': False}
            if value['frame'] and 'at' in query:
                value['frame']['sim_time'] = max(0., min(120., float(query['at'][0])))
                value.update(replay=True, viewer_available=False)
            for actor, order in self.orders.items():
                if actor in value['actors']:
                    value['actors'][actor]['operator_command'] = order
            return value

    def command(self, body):
        with self.lock:
            if body.get('run_id') != self.fixture['run_id']:
                raise ValueError('任务已切换，请重新打开命令面板。')
            if self.scenario not in ('running', 'waiting', 'fault'):
                raise ValueError('Mock：仅在运行状态下接收命令。')
            actor, action = body.get('actor'), body.get('action')
            if actor not in self.fixture['actors']:
                raise ValueError('Mock：未知机器人')
            if action == 'text':
                raise ValueError('Mock 不解析自然语言；请使用暂停、恢复或分区按钮。')
            if action not in ('pause', 'resume', 'visit'):
                raise ValueError('Mock：未知命令')
            if action == 'visit' and body.get('sector') not in {s['id'] for s in self.fixture['scene']['cooperation']['exploration']['sectors']}:
                raise ValueError('Mock：无效分区')
            order = dict(id='mock-command', actor=actor, action=action, status={'pause':'paused','resume':'resumed','visit':'queued'}[action], sector=body.get('sector'), issued_at=120., source='operator')
            self.orders[actor] = order
            return order


def handler(preview, backend):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, data, content_type='application/json; charset=utf-8'):
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def proxy(self, body=None):
            req = Request(backend+self.path, data=body, method=self.command,
                          headers={'Content-Type':'application/json'})
            try:
                with urlopen(req, timeout=20) as response:
                    self.respond(response.status, response.read(), response.headers.get('Content-Type','application/json'))
            except HTTPError as error:
                self.respond(error.code, error.read(), error.headers.get('Content-Type','application/json'))
            except URLError:
                self.respond(502, {'error':'本地后端不可达，请检查 SSH 隧道及控制台端口。'})

        def do_GET(self):
            parsed = urlsplit(self.path)
            path, query = parsed.path, parse_qs(parsed.query)
            if path in API_PATHS and backend:
                return self.proxy()
            try:
                if path == '/health':
                    return self.respond(200, dict(ok=True,service='atlas-ui-mock',mock=True))
                if path == '/api/state':
                    return self.respond(200, preview.state(query))
                if path == '/api/timeline':
                    return self.respond(200, dict(run_id='platform_mock_ui',markers=[]))
                if path == '/':
                    data = (ROOT/'web/index.html').read_text(encoding='utf-8')
                    if not backend:
                        options = ''.join(f'<option {"selected" if name==preview.scenario else ""}>{name}</option>' for name in SCENARIOS)
                        toolbar = '<div style="position:fixed;bottom:4px;right:4px;z-index:99999;background:#fff1b8;color:#222;padding:6px;font:12px sans-serif">MOCK · 合成数据 <select aria-label="Mock 场景" onchange="fetch(\'/__dev/scenario\',{method:\'POST\',headers:{\'Content-Type\':\'application/json\'},body:JSON.stringify({scenario:this.value})}).then(()=>location.reload())">'+options+'</select></div>'
                        data = data.replace('</body>',toolbar+'</body>')
                    return self.respond(200, data.encode('utf-8'),'text/html; charset=utf-8')
                files = {'/'+p.name:p for p in (ROOT/'web').iterdir() if p.is_file()}
                files.update({'/mock-assets/'+p.name:p for p in (ROOT/'mock-assets').iterdir() if p.is_file()})
                if path in files:
                    return self.respond(200,files[path].read_bytes(),mimetypes.guess_type(path)[0] or 'application/octet-stream')
                return self.respond(404, {'error':'页面不存在'})
            except (ValueError, KeyError) as error:
                return self.respond(503 if preview.scenario=='disconnected' else 400, {'error':str(error)})

        def do_POST(self):
            try:
                size = int(self.headers.get('Content-Length','0'))
                if size < 0 or size > 8192:
                    raise ValueError('请求过长')
                raw = self.rfile.read(size)
                # Consume the bounded body before rejection; closing with unread data
                # can reset the connection before the client receives the error on Windows.
                origin = self.headers.get('Origin')
                if origin and origin != 'http://'+self.headers.get('Host',''):
                    raise ValueError('请从本机预览页面提交操作')
                path = urlsplit(self.path).path
                if backend and path in API_PATHS:
                    return self.proxy(raw)
                body = json.loads(raw or b'{}')
                if not isinstance(body, dict):
                    raise ValueError('请求须为 JSON 对象')
                if path == '/__dev/scenario' and not backend:
                    if body.get('scenario') not in SCENARIOS:
                        raise ValueError('未知 Mock 场景')
                    with preview.lock:
                        preview.scenario = body['scenario']
                        preview.orders.clear()
                    return self.respond(200, dict(mock=True,scenario=preview.scenario))
                if path == '/api/start' and not backend:
                    with preview.lock:
                        preview.scenario = 'running'
                        preview.orders.clear()
                    return self.respond(200,dict(started=True,run_id='platform_mock_ui',mock=True))
                if path == '/api/stop' and not backend:
                    preview.scenario = 'stopped'
                    return self.respond(200,dict(stopped=True,mock=True))
                if path == '/api/command' and not backend:
                    return self.respond(200,preview.command(body))
                if path == '/api/view' and not backend:
                    return self.respond(200,dict(image='/mock-assets/scene.svg',camera=preview.fixture['frame']['camera'],mock=True))
                if path == '/api/sensor' and not backend:
                    actor = body.get('actor')
                    if actor not in preview.fixture['frame']['agents']:
                        raise ValueError('无效机器人')
                    return self.respond(200,dict(actor=actor,sim_time=120.,state=preview.fixture['frame']['agents'][actor],
                        camera=dict(mode=body.get('camera_mode','onboard'),image='/mock-assets/scene.svg'),
                        lidar=dict(valid_hits=0,ranges_m=[None]*72,angles_deg=list(range(0,360,5)),elevations_deg=[0],max_range_m=20),mock=True))
                return self.respond(404,{'error':'操作不存在'})
            except (ValueError, KeyError) as error:
                return self.respond(400,{'error':str(error)})

        def log_message(self, *args):
            pass
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=31900)
    parser.add_argument('--scenario', choices=SCENARIOS, default='running')
    parser.add_argument('--backend', help='Proxy real API to an existing loopback HTTP backend, e.g. http://127.0.0.1:31880')
    args = parser.parse_args()
    backend = (args.backend or '').rstrip('/') or None
    if backend:
        parsed = urlsplit(backend)
        if parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1','localhost','::1') or parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
            parser.error('--backend must be a loopback HTTP origin')
    server = ThreadingHTTPServer(('127.0.0.1',args.port),handler(Preview(args.scenario),backend))
    print(f'ATLAS UI: http://127.0.0.1:{args.port}/ [{"REAL BACKEND" if backend else "MOCK"}]',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
