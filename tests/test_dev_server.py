from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dev_server import Preview, handler


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.preview = Preview('running')
        cls.server = ThreadingHTTPServer(('127.0.0.1',0),handler(cls.preview,None))
        cls.thread = Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        self.preview.scenario = 'running'
        self.preview.orders.clear()

    def request(self,path,body=None,headers=None):
        data = None if body is None else json.dumps(body).encode()
        with urlopen(Request(self.base+path,data=data,headers=headers or {}),timeout=5) as response:
            return response.status,response.read(),response.headers

    def test_running_fixture_and_static_assets(self):
        status,raw,_ = self.request('/api/state')
        state = json.loads(raw)
        self.assertEqual(status,200)
        self.assertEqual(len(state['actors']),10)
        self.assertEqual(state['frame']['search_mission']['visited_count'],8)
        for route in ('/','/atlas.js','/console.js','/atlas.css','/console.css','/mock-assets/scene.svg'):
            self.assertEqual(self.request(route)[0],200)
        self.assertIn(b'MOCK',self.request('/')[1])

    def test_scenarios_and_empty_state(self):
        for name in ('ready','idle','starting','waiting','fault','incomplete','completed','stopped'):
            self.request('/__dev/scenario',{'scenario':name})
            state = json.loads(self.request('/api/state')[1])
            if name in ('idle','starting'):
                self.assertIsNone(state['frame'])
            elif name == 'fault':
                self.assertEqual(state['actors']['G1']['action']['status'],'failed')
            else:
                self.assertIsNotNone(state['frame'])

    def test_command_receipt_and_stale_run_rejection(self):
        order = {'run_id':'platform_mock_ui','actor':'G2','action':'pause'}
        receipt = json.loads(self.request('/api/command',order)[1])
        self.assertEqual(receipt['status'],'paused')
        self.assertEqual(json.loads(self.request('/api/state')[1])['actors']['G2']['operator_command'],receipt)
        with self.assertRaises(HTTPError) as caught:
            self.request('/api/command',dict(order,run_id='old'))
        self.assertEqual(caught.exception.code,400)

    def test_mock_text_command_explicitly_unsupported(self):
        with self.assertRaises(HTTPError) as caught:
            self.request('/api/command',dict(run_id='platform_mock_ui',actor='G1',action='text',instruction='暂停'))
        self.assertIn('Mock',json.loads(caught.exception.read())['error'])

    def test_stop_blocks_commands_and_start_resets(self):
        self.request('/api/stop',{})
        with self.assertRaises(HTTPError):
            self.request('/api/command',dict(run_id='platform_mock_ui',actor='G1',action='pause'))
        self.request('/api/start',{'mission':'UI test','scene':'scene_002'})
        self.assertEqual(json.loads(self.request('/api/state')[1])['phase'],'running')

    def test_replay_and_sensors(self):
        state = json.loads(self.request('/api/state?at=40')[1])
        self.assertTrue(state['replay'])
        self.assertFalse(state['viewer_available'])
        self.assertEqual(state['frame']['sim_time'],40.)
        sensor = json.loads(self.request('/api/sensor',dict(actor='G1',camera_mode='onboard'))[1])
        self.assertTrue(sensor['mock'])
        self.assertEqual(sensor['lidar']['valid_hits'],0)

    def test_disconnected_returns_service_error(self):
        self.request('/__dev/scenario',{'scenario':'disconnected'})
        with self.assertRaises(HTTPError) as caught:
            self.request('/api/state')
        self.assertEqual(caught.exception.code,503)

    def test_rejects_cross_origin_and_non_object(self):
        for body,headers in (({}, {'Origin':'http://example.invalid'}),([], {})):
            with self.assertRaises(HTTPError) as caught:
                self.request('/api/start',body,headers)
            self.assertEqual(caught.exception.code,400)

    def test_only_explicit_static_files_are_served(self):
        for route in ('/dev_server.py','/SOURCE_MANIFEST.json','/../README.md','/reference/legacy-maintenance/maintenance.html'):
            with self.assertRaises(HTTPError) as caught:
                self.request(route)
            self.assertEqual(caught.exception.code,404)

    def test_proxy_passes_status_body_and_query_without_mock_banner(self):
        class Backend(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'path':self.path}).encode())
            def do_POST(self):
                body = self.rfile.read(int(self.headers['Content-Length']))
                self.send_response(400)
                self.send_header('Content-Type','application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error':'backend rejection','request':json.loads(body)}).encode())
            def log_message(self,*args):
                pass
        upstream = ThreadingHTTPServer(('127.0.0.1',0),Backend)
        upstream_thread = Thread(target=upstream.serve_forever,daemon=True)
        upstream_thread.start()
        proxy = ThreadingHTTPServer(('127.0.0.1',0),handler(self.preview,f'http://127.0.0.1:{upstream.server_port}'))
        proxy_thread = Thread(target=proxy.serve_forever,daemon=True)
        proxy_thread.start()
        base = f'http://127.0.0.1:{proxy.server_port}'
        try:
            with urlopen(base+'/api/state?at=12',timeout=5) as response:
                self.assertEqual(json.load(response)['path'],'/api/state?at=12')
            with urlopen(base,timeout=5) as response:
                self.assertNotIn(b'MOCK',response.read())
            with self.assertRaises(HTTPError) as caught:
                urlopen(Request(base+'/api/command',data=b'{"action":"pause"}',headers={'Content-Type':'application/json'}),timeout=5)
            self.assertEqual(caught.exception.code,400)
            self.assertEqual(json.loads(caught.exception.read())['request']['action'],'pause')
        finally:
            proxy.shutdown();proxy.server_close();proxy_thread.join()
            upstream.shutdown();upstream.server_close();upstream_thread.join()


if __name__ == '__main__':
    unittest.main()
