"""Dev-only stand-in for MOSIP's kernel-notification-service (NOT MOSIP code).
It imitates the contract the cancellation service uses: POST /v1/notifier/sms/send (JSON wrapper) and
POST /v1/notifier/email/send (multipart form), answers with the MOSIP response wrapper, and keeps what it received so you can read it at
GET /messages (JSON). Nothing is sent anywhere. Messages are held in memory only."""
import json, re, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MESSAGES = []
MAX = 200

def wrapper(response=None, errors=None):
    return json.dumps({"id": None, "version": None, "responsetime": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
                       "metadata": None, "response": response, "errors": errors})

def parse_form(body, ctype):
    m = re.search(r'boundary=(.+)', ctype or '')
    if not m: return {}
    out = {}
    for part in body.split(('--' + m.group(1).strip('"')).encode()):
        h, _, v = part.partition(b'\r\n\r\n')
        n = re.search(rb'name="([^"]+)"', h)
        if n: out[n.group(1).decode()] = v.rstrip(b'\r\n-').decode('utf-8', 'replace')
    return out

class H(BaseHTTPRequestHandler):
    def _send(self, code, text, ctype='application/json'):
        b = text.encode(); self.send_response(code); self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def read_body(self):
        if 'chunked' in (self.headers.get('Transfer-Encoding') or '').lower():
            out = b''
            while True:
                size = int(self.rfile.readline().split(b';')[0].strip() or b'0', 16)
                if size == 0:
                    self.rfile.readline(); break
                out += self.rfile.read(size); self.rfile.readline()
            return out
        return self.rfile.read(int(self.headers.get('Content-Length') or 0))

    def do_GET(self):
        if self.path == '/health': return self._send(200, '{"status":"UP"}')
        if self.path == '/messages': return self._send(200, json.dumps(MESSAGES[::-1], indent=2))
        self._send(404, '{}')

    def do_POST(self):
        body = self.read_body()
        if self.path.endswith('/sms/send'):
            try: req = json.loads(body)['request']; number, message = req['number'], req['message']
            except Exception: return self._send(200, wrapper(errors=[{"errorCode": "KER-MOCK-001", "message": "Invalid request"}]))
            if not number or not message: return self._send(200, wrapper(errors=[{"errorCode": "KER-MOCK-002", "message": "number and message are required"}]))
            MESSAGES.append({"at": time.strftime("%H:%M:%S"), "channel": "SMS", "to": number, "message": message})
            del MESSAGES[:-MAX]
            print("SMS received", flush=True)      # recipient and text are not printed to the log
            return self._send(200, wrapper({"status": "success", "message": "SMS request sent"}))
        if self.path.endswith('/email/send'):
            f = parse_form(body, self.headers.get('Content-Type'))
            if not f.get('mailTo') or not f.get('mailContent'): return self._send(200, wrapper(errors=[{"errorCode": "KER-MOCK-003", "message": "mailTo and mailContent are required"}]))
            MESSAGES.append({"at": time.strftime("%H:%M:%S"), "channel": "EMAIL", "to": f['mailTo'], "subject": f.get('mailSubject'), "message": f['mailContent']})
            del MESSAGES[:-MAX]
            print("EMAIL received", flush=True)
            return self._send(200, wrapper({"status": "success", "message": "Email request sent"}))
        self._send(404, '{}')

    def log_message(self, *a): pass

    def handle(self):
        try: super().handle()
        except Exception: pass

if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 8083), H).serve_forever()
