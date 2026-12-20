"""Google Antigravity native hooks. The client owns all ordinary permissions."""
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

if __package__:
    from .protocol import validate_decision
    from .service_endpoint import resolve_port
else:
    # This absolute entry point runs under -I -S, never import from the workspace.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from protocol import validate_decision
    from service_endpoint import resolve_port

DATA = Path(__file__).resolve().parents[1] / '.local'
ADAPTER = 'antigravity-hook'
FILES = {'read_file': 'Read', 'view_file': 'Read', 'write_file': 'Write',
         'write_to_file': 'Write', 'edit_file': 'Edit', 'replace_file_content': 'Edit',
         'multi_replace_file_content': 'Edit'}


def normalize(payload):
    """Keep only actionable fields. Bind retries to all args without forwarding file bodies."""
    call = payload['toolCall']
    session, identity, name = payload['conversationId'], call['id'], call['name']
    if not all(isinstance(s, str) and 0 < len(s) <= 200 for s in (session, identity, name)):
        raise ValueError('invalid tool identity')
    if payload['hookEventName'] == 'PostToolUse':
        return '/api/receipt', dict(adapter=ADAPTER, session_id=session, call_id=identity,
                                    status='failed' if payload.get('error') else 'tool_returned')
    args = call.get('args', {})
    if not isinstance(args, dict) or payload['hookEventName'] != 'PreToolUse':
        raise ValueError('invalid tool event')
    signature = json.dumps([name, args], sort_keys=True, separators=(',', ':')).encode()
    fields = {'native_args_digest': hashlib.sha256(signature).hexdigest()}
    tool = name
    if name == 'run_command':
        tool = 'Bash'
        fields['command'] = args.get('CommandLine')
    elif name in FILES:
        tool = FILES[name]
        fields['file_path'] = args.get('Path') or args.get('AbsolutePath') or args.get('TargetFile')
    if not all(isinstance(v, str) and v for v in fields.values()):
        raise ValueError('missing tool arguments')
    action = dict(session_id=session, tool_use_id=identity, tool_name=tool, tool_input=fields)
    if payload.get('cwd'):
        action['cwd'] = payload['cwd']
    return '/api/antigravity/check', dict(payload=action)


def notify(endpoint, body):
    token_file = DATA / 'access-token'
    port = resolve_port(token_file)
    request = urllib.request.Request(
        f'http://127.0.0.1:{port}{endpoint}', json.dumps(body).encode(),
        {'Authorization': 'Bearer ' + token_file.read_text(encoding='utf-8').strip(),
         'Content-Type': 'application/json'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=3) as response:
        raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError('oversize response')
        return json.loads(raw)


def decide(stream):
    strict = post = False
    try:
        modes = DATA / 'runtime-modes.json'
        if modes.exists():
            strict = True
            strict = json.loads(modes.read_text(encoding='utf-8')).get(ADAPTER, 'observe') != 'observe'
        raw = stream.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError('oversize payload')
        payload = json.loads(raw)
        post = payload.get('hookEventName') == 'PostToolUse'
        endpoint, body = normalize(payload)
        if not post:
            body['mode'] = 'protect' if strict else 'observe'
        result = notify(endpoint, body)
        if not post:
            verdict = validate_decision(result)['verdict']
            if verdict == 'review':
                return dict(decision='deny', reason='AI Guardian: review this action in Guardian, then retry if approved.')
            if verdict == 'deny':
                return dict(decision='deny', reason='AI Guardian: blocked by policy. Check the event in Guardian.')
    except Exception:
        if strict and not post:
            return dict(decision='deny', reason='AI Guardian: strict protection unavailable. Check Guardian.')
    # Never auto-approve, change tool output or echo a prompt/error.
    return {}


if __name__ == '__main__':
    print(json.dumps(decide(sys.stdin.buffer)))
