"""The gateway contract Lapi relies on, checked against a fake provider. No test calls a real model."""
import json

import httpx

import fake_upstream

ALIASES = {'chat', 'small', 'vision', 'embedding'}


def test_lists_the_aliases(client):
    response = client.get('/models')
    assert response.status_code == 200
    assert ALIASES <= {m['id'] for m in response.json()['data']}


def test_refuses_a_caller_without_the_key(gateway):
    response = httpx.post(gateway + '/v1/chat/completions', json={'model': 'chat', 'messages': [{'role': 'user', 'content': 'hi'}]})
    assert response.status_code in (401, 403)
    assert not fake_upstream.REQUESTS


def test_chat_alias_reaches_the_provider_model_with_the_provider_key(client):
    response = client.post('/chat/completions', json={'model': 'chat', 'messages': [{'role': 'user', 'content': 'hi'}]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['choices'][0]['message']['content'] == 'ok'
    assert body['usage']['total_tokens'] == 13
    sent = fake_upstream.REQUESTS[-1]
    assert sent['payload']['model'] == 'gpt-4.1-mini'
    assert sent['auth'] == 'Bearer ' + fake_upstream.KEY  # the caller never sees or sends the provider key


def test_unknown_alias_is_refused(client):
    response = client.post('/chat/completions', json={'model': 'gpt-5-everything', 'messages': [{'role': 'user', 'content': 'hi'}]})
    assert response.status_code in (400, 404)
    assert not fake_upstream.REQUESTS


def test_streaming_reports_usage(client):
    events = []
    with client.stream('POST', '/chat/completions', json={'model': 'chat', 'stream': True, 'stream_options': {'include_usage': True},
                                                         'messages': [{'role': 'user', 'content': 'hi'}]}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith('data:') and line[5:].strip() != '[DONE]':
                events.append(json.loads(line[5:]))
    text = ''.join((e['choices'][0]['delta'].get('content') or '') for e in events if e.get('choices'))
    assert text == 'ok'
    assert any((e.get('usage') or {}).get('total_tokens') for e in events)


def test_tool_calls_pass_through(client):
    tools = [{'type': 'function', 'function': {'name': 'search_knowledge', 'description': 'Search',
                                               'parameters': {'type': 'object', 'properties': {'query': {'type': 'string'}}, 'required': ['query']}}}]
    response = client.post('/chat/completions', json={'model': 'chat', 'tools': tools, 'messages': [{'role': 'user', 'content': 'find'}]})
    assert response.status_code == 200, response.text
    call = response.json()['choices'][0]['message']['tool_calls'][0]
    assert call['function']['name'] == 'search_knowledge'
    assert json.loads(call['function']['arguments']) == {'query': 'fixtures'}
    assert fake_upstream.REQUESTS[-1]['payload']['tools'][0]['function']['name'] == 'search_knowledge'


def test_embedding_alias_returns_1536_dimensions(client):
    response = client.post('/embeddings', json={'model': 'embedding', 'input': ['one', 'two']})
    assert response.status_code == 200, response.text
    rows = response.json()['data']
    assert len(rows) == 2 and all(len(r['embedding']) == 1536 for r in rows)
    assert fake_upstream.REQUESTS[-1]['payload']['model'] == 'text-embedding-3-small'


def test_no_silent_retries(client):
    """A provider refusal reaches Lapi once; the gateway must not retry and spend credit again."""
    fake_upstream.KEY_BACKUP = fake_upstream.KEY
    fake_upstream.KEY = 'sk-other'  # the provider now refuses the configured key
    try:
        response = client.post('/chat/completions', json={'model': 'chat', 'messages': [{'role': 'user', 'content': 'hi'}]})
    finally:
        fake_upstream.KEY = fake_upstream.KEY_BACKUP
    assert response.status_code >= 400
    assert len([r for r in fake_upstream.REQUESTS if r['path'].endswith('/chat/completions')]) == 1


# Claude through the gateway: Lapi speaks OpenAI's format, the gateway translates to Anthropic's Messages API.
CLAUDE = ('claude-opus-5-5', 'claude-haiku-5-5')


def test_lists_lapis_registered_models(client):
    ids = {m['id'] for m in client.get('/models').json()['data']}
    assert {'claude-opus-5-5', 'claude-haiku-5-5', 'gpt-6.1-terra', 'gpt-4o-mini', 'text-embedding-3-small'} <= ids


def test_claude_reaches_anthropic_with_the_anthropic_key_only(client):
    for alias in CLAUDE:
        response = client.post('/chat/completions', json={'model': alias, 'max_tokens': 50, 'messages': [{'role': 'user', 'content': 'hi'}]})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body['choices'][0]['message']['content'] == 'ok'
        assert body['usage']['total_tokens'] == 13
        sent = fake_upstream.REQUESTS[-1]
        assert sent['path'].endswith('/v1/messages') and sent['payload']['model'] == alias
        assert sent['x_api_key'] == fake_upstream.ANTHROPIC_KEY and sent['auth'] is None  # never the OpenAI key


def test_claude_tool_calls_come_back_in_openai_format(client):
    tools = [{'type': 'function', 'function': {'name': 'search_knowledge', 'description': 'Search',
                                               'parameters': {'type': 'object', 'properties': {'query': {'type': 'string'}}, 'required': ['query']}}}]
    response = client.post('/chat/completions', json={'model': 'claude-opus-5-5', 'max_tokens': 50, 'tools': tools,
                                                      'messages': [{'role': 'user', 'content': 'find'}]})
    assert response.status_code == 200, response.text
    choice = response.json()['choices'][0]
    call = choice['message']['tool_calls'][0]
    assert choice['finish_reason'] == 'tool_calls'
    assert call['function']['name'] == 'search_knowledge'
    assert json.loads(call['function']['arguments']) == {'query': 'fixtures'}
    sent = fake_upstream.REQUESTS[-1]['payload']
    assert sent['tools'][0]['name'] == 'search_knowledge' and 'input_schema' in sent['tools'][0]


def test_claude_streaming_reports_usage(client):
    events = []
    with client.stream('POST', '/chat/completions', json={'model': 'claude-haiku-5-5', 'max_tokens': 50, 'stream': True,
                                                         'stream_options': {'include_usage': True},
                                                         'messages': [{'role': 'user', 'content': 'hi'}]}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith('data:') and line[5:].strip() != '[DONE]':
                events.append(json.loads(line[5:]))
    assert ''.join((e['choices'][0]['delta'].get('content') or '') for e in events if e.get('choices')) == 'ok'
    assert any((e.get('usage') or {}).get('total_tokens') for e in events)
