"""Real installed SDK over a fictional local HTTP fixture; no live service key."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest
from nstdata_ai_crawl import NstDataClient
from collect import capture,REQUEST_FORMAT

class SDKTests(unittest.TestCase):
    def request(self,case):
        seen=[]
        content='# Original SDK fixture\n\nMeadow CLI.\n' if REQUEST_FORMAT=='markdown' else '<html><head><title>Original SDK fixture</title></head><body>Example</body></html>'
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                seen.append((self.path,json.loads(self.rfile.read(int(self.headers['Content-Length']))),self.headers.get('x-api-key')))
                if case=='error':self.send_response(503);self.end_headers();return
                key={'markdown':'markdownRef','html':'htmlRef','rawData':'rawDataRef'}[REQUEST_FORMAT]
                data={key:'original-ref','metadata':{'statusCode':404 if case=='target404' else 200},'truncated':None if case=='unknown' else False}
                if case=='inline':
                    data.pop(key);data[REQUEST_FORMAT]=content
                value={'code':200,'err':False,'data':{'id':'original-task','status':'completed','success':True,'data':data}}
                self.send_response(200);self.end_headers();self.wfile.write(json.dumps(value).encode())
            def do_GET(self):
                seen.append((self.path,None,self.headers.get('x-api-key')))
                self.send_response(200);self.end_headers();self.wfile.write(content.encode())
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with tempfile.TemporaryDirectory() as directory:
                    out=Path(directory)/'capture'
                    with NstDataClient('fictional-test-token',base_url=f'http://127.0.0.1:{server.server_port}') as client:rows=capture(['https://example.test/source'],out,client)
                    files=list((out/'pages').iterdir());saved=files[0].read_text() if files else None
                    return rows,seen,saved
            finally:server.shutdown();thread.join()
    def test_reference_content_and_authentication(self):
        rows,seen,saved=self.request('reference')
        self.assertTrue(saved);self.assertEqual(seen[0][1]['formats'],[REQUEST_FORMAT]);self.assertFalse(seen[0][1]['onlyMainContent'])
        self.assertIn('st=original-ref',seen[1][0]);self.assertTrue(all(item[2]=='fictional-test-token' for item in seen));self.assertEqual(rows[0]['task_id'],'original-task')
    def test_inline_content(self):
        rows,seen,saved=self.request('inline');self.assertTrue(saved);self.assertEqual(len(seen),1)
    def test_unknown_truncation_is_not_saved(self):
        rows,seen,saved=self.request('unknown');self.assertIsNone(saved);self.assertEqual(len(seen),1)
    def test_target404_is_not_saved(self):
        rows,seen,saved=self.request('target404');self.assertIsNone(saved);self.assertEqual(rows[0]['http_status'],404);self.assertEqual(len(seen),1)
    def test_transport_error_is_a_recorded_gap(self):
        rows,seen,saved=self.request('error');self.assertIsNone(saved);self.assertEqual(rows[0]['error_kind'],'http')
