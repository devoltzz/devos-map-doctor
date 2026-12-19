# The guard workflow: the patterns of a download-and-run command, the hide and the warning.
import json
import os
import re
import sys
import urllib.request

PATTERNS = (
    ('powershell-run', r'\biex\b|\binvoke-expression\b'),
    (
        'powershell-encoded',
        r'\bpowershell(?:\.exe)?\b[^\n]{0,80}?\s-(?:e|ec|en|enc|encodedcommand)\s+[A-Za-z0-9+/=]{16,}',
    ),
    (
        'powershell-download-run',
        r'\b(?:irm|iwr|invoke-restmethod|invoke-webrequest)\b[^\n]{0,200}\|\s*(?:iex|invoke-expression)\b',
    ),
    ('shell-pipe', r'\b(?:curl|wget)\b[^\n|]{0,200}\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b'),
    ('mshta', r'\bmshta(?:\.exe)?\s+["\']?(?:https?:|vbscript:|javascript:)'),
    ('certutil-download', r'\bcertutil(?:\.exe)?\b[^\n]{0,60}-urlcache\b'),
    ('bitsadmin-download', r'\bbitsadmin(?:\.exe)?\b[^\n]{0,60}/transfer\b'),
    ('regsvr32-remote', r'\bregsvr32(?:\.exe)?\b[^\n]{0,60}/i:\s*https?:'),
)
RX = [(name, re.compile(rx, re.I)) for name, rx in PATTERNS]
TRUSTED = ('OWNER', 'MEMBER', 'COLLABORATOR')
WARNING = ('A comment in this thread was hidden automatically: it asked to run a command that downloads and runs a '
           'program on your computer. Please do not run commands posted in comments. Neither the Doctor nor the game '
           'ever needs one. If you already ran it, scan that computer with an antivirus and change the passwords used '
           'on it.')
MARK = '<!-- comment-guard -->'


def matches(text):
    return [name for name, rx in RX if rx.search(text or '')]


def api(method, url, token, body=None):
    data = None if body is None else json.dumps(body).encode('utf-8')
    req = urllib.request.Request(url, data=data, method=method, headers={
        'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json',
        'Content-Type': 'application/json', 'User-Agent': 'comment-guard'})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


def hide(node_id, token, api_url):
    query = ('mutation($id: ID!) { minimizeComment(input: {subjectId: $id, classifier: SPAM}) '
             '{ minimizedComment { isMinimized } } }')
    out = api('POST', api_url + '/graphql', token, {'query': query, 'variables': {'id': node_id}})
    if out.get('errors'):
        raise RuntimeError(out['errors'])


def warned(issue_url, token):
    page = api('GET', issue_url + '/comments?per_page=100', token) or []
    return any(MARK in (c.get('body') or '') for c in page)


def main(argv):
    if len(argv) > 2 and argv[1] == '--check':
        found = matches(open(argv[2], encoding='utf-8').read())
        print(', '.join(found) or 'nothing')
        return 1 if found else 0
    event = json.load(open(argv[1] if len(argv) > 1 else os.environ['GITHUB_EVENT_PATH'], encoding='utf-8'))
    token = os.environ['GH_TOKEN']
    api_url = os.environ.get('GITHUB_API_URL', 'https://api.github.com')
    comment, issue = event.get('comment'), event.get('issue') or event.get('pull_request') or {}
    subject = comment or issue
    if not subject or subject.get('author_association') in TRUSTED:
        print('nothing to check')
        return 0
    found = matches(subject.get('body'))
    if not found:
        print('clean')
        return 0
    print('matched: %s (%s)' % (', '.join(found), subject.get('html_url')))
    if comment:
        hide(comment['node_id'], token, api_url)
        print('hidden')
    issue_url = issue.get('url')
    if issue_url and '/pulls/' in issue_url:
        issue_url = issue_url.replace('/pulls/', '/issues/')
    if issue_url and not warned(issue_url, token):
        api('POST', issue_url + '/comments', token, {'body': WARNING + '\n\n' + MARK})
        print('warned')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
