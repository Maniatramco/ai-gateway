"""A fake OpenAI-compatible provider for the offline tests. It never calls a real model.

It answers OpenAI's /v1/chat/completions (plain, streamed and with tool calls) and /v1/embeddings, and
Anthropic's /v1/messages (plain, streamed and with tool use), records each request it receives in REQUESTS,
and refuses any request without the expected key.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = 'sk-fake-provider-key'
ANTHROPIC_KEY = 'sk-ant-fake-provider-key'
REQUESTS = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        length = int(self.headers.get('Content-Length') or 0)
        payload = json.loads(self.rfile.read(length) or b'{}')
        REQUESTS.append({'path': self.path, 'payload': payload, 'auth': self.headers.get('Authorization'),
                         'x_api_key': self.headers.get('x-api-key')})
        if self.path.endswith('/messages'):
            return self._anthropic(payload)
        if self.headers.get('Authorization') != 'Bearer ' + KEY:
            return self._send(401, {'error': {'message': 'bad key', 'type': 'invalid_request_error'}})
        if self.path.endswith('/embeddings'):
            inputs = payload['input'] if isinstance(payload['input'], list) else [payload['input']]
            return self._send(200, {'object': 'list', 'model': payload['model'],
                                    'data': [{'object': 'embedding', 'index': i, 'embedding': [0.001] * 1536} for i, _ in enumerate(inputs)],
                                    'usage': {'prompt_tokens': 3 * len(inputs), 'total_tokens': 3 * len(inputs)}})
        if self.path.endswith('/chat/completions'):
            usage = {'prompt_tokens': 11, 'completion_tokens': 2, 'total_tokens': 13}
            if payload.get('tools'):
                message = {'role': 'assistant', 'content': None, 'tool_calls': [
                    {'id': 'call_1', 'type': 'function', 'function': {'name': payload['tools'][0]['function']['name'], 'arguments': '{"query": "fixtures"}'}}]}
                finish = 'tool_calls'
            else:
                message = {'role': 'assistant', 'content': 'ok'}
                finish = 'stop'
            if payload.get('stream'):
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                for chunk in ({'content': 'o'}, {'content': 'k'}):
                    event = {'id': 'c1', 'object': 'chat.completion.chunk', 'created': 0, 'model': payload['model'],
                             'choices': [{'index': 0, 'delta': chunk, 'finish_reason': None}]}
                    self.wfile.write(b'data: ' + json.dumps(event).encode() + b'\n\n')
                done = {'id': 'c1', 'object': 'chat.completion.chunk', 'created': 0, 'model': payload['model'],
                        'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}], 'usage': usage}
                self.wfile.write(b'data: ' + json.dumps(done).encode() + b'\n\ndata: [DONE]\n\n')
                return
            return self._send(200, {'id': 'c1', 'object': 'chat.completion', 'created': 0, 'model': payload['model'],
                                    'choices': [{'index': 0, 'message': message, 'finish_reason': finish}], 'usage': usage})
        return self._send(404, {'error': {'message': 'unknown path'}})


    def _anthropic(self, payload):
        if self.headers.get('x-api-key') != ANTHROPIC_KEY:
            return self._send(401, {'type': 'error', 'error': {'type': 'authentication_error', 'message': 'bad key'}})
        usage = {'input_tokens': 11, 'output_tokens': 2}
        if payload.get('tools'):
            content = [{'type': 'tool_use', 'id': 'toolu_1', 'name': payload['tools'][0]['name'], 'input': {'query': 'fixtures'}}]
            stop = 'tool_use'
        else:
            content = [{'type': 'text', 'text': 'ok'}]
            stop = 'end_turn'
        message = {'id': 'msg_1', 'type': 'message', 'role': 'assistant', 'model': payload['model'], 'content': content,
                   'stop_reason': stop, 'stop_sequence': None, 'usage': usage}
        if not payload.get('stream'):
            return self._send(200, message)
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()

        def event(kind, body):
            body = dict(body, type=kind)
            self.wfile.write(('event: ' + kind + '\ndata: ' + json.dumps(body) + '\n\n').encode())
        event('message_start', {'message': dict(message, content=[], stop_reason=None, usage={'input_tokens': 11, 'output_tokens': 0})})
        event('content_block_start', {'index': 0, 'content_block': {'type': 'text', 'text': ''}})
        for piece in ('o', 'k'):
            event('content_block_delta', {'index': 0, 'delta': {'type': 'text_delta', 'text': piece}})
        event('content_block_stop', {'index': 0})
        event('message_delta', {'delta': {'stop_reason': 'end_turn', 'stop_sequence': None}, 'usage': {'output_tokens': 2}})
        event('message_stop', {})


def start(port=0):
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
