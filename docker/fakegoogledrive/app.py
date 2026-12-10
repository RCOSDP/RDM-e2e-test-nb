"""FakeGoogleDrive serves the Google OAuth 2.0 and Drive v2 endpoints used by RDM and WaterButler."""
import hashlib
import mimetypes
import os
import re
import secrets
import tempfile
import threading
from datetime import datetime, timezone
from itertools import count
from urllib.parse import urlencode

from flask import Flask, abort, jsonify, redirect, render_template_string, request, send_file

app = Flask(__name__)
CLIENT_ID = os.environ['FAKEGOOGLEDRIVE_CLIENT_ID']
CLIENT_SECRET = os.environ['FAKEGOOGLEDRIVE_CLIENT_SECRET']
REDIRECT_URI = os.environ['FAKEGOOGLEDRIVE_REDIRECT_URI']
DATA_DIR = tempfile.mkdtemp(prefix='fakegoogledrive-')
FOLDER_MIME_TYPE = 'application/vnd.google-apps.folder'
ACCOUNTS = {
    'drive-user-1': {'sub': '100000000000000000001', 'name': 'Drive User 1', 'folder': 'e2e-folder-1'},
    'drive-user-2': {'sub': '100000000000000000002', 'name': 'Drive User 2', 'folder': 'e2e-folder-2'},
}

lock = threading.Lock()
ids = count(1)
codes = {}
access_tokens = {}
refresh_tokens = {}
uploads = {}
files = {}


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'


def new_id(prefix):
    return f'{prefix}{next(ids):08d}'


def create_item(account, title, mime_type, parent_id):
    item_id = new_id('f')
    timestamp = now()
    files[item_id] = {
        'id': item_id, 'account': account, 'title': title, 'mimeType': mime_type,
        'parents': [parent_id] if parent_id else [], 'trashed': False,
        'createdDate': timestamp, 'modifiedDate': timestamp, 'version': 1, 'revisions': [],
    }
    return files[item_id]


for _account, _info in ACCOUNTS.items():
    _info['root'] = create_item(_account, 'My Drive', FOLDER_MIME_TYPE, None)['id']
    create_item(_account, _info['folder'], FOLDER_MIME_TYPE, _info['root'])


def account_of_request():
    header = request.headers.get('Authorization', '')
    if not header.startswith('Bearer '):
        abort(401)
    account = access_tokens.get(header.removeprefix('Bearer '))
    if account is None:
        abort(401)
    return account


def owned_item(account, item_id):
    item = files.get(item_id)
    if item is None or item['account'] != account:
        abort(404)
    return item


def serialize_revision(item, revision):
    return {
        'kind': 'drive#revision', 'id': revision['id'], 'etag': f'"{revision["id"]}"',
        'mimeType': item['mimeType'], 'modifiedDate': revision['modifiedDate'],
        'originalFilename': revision['originalFilename'], 'md5Checksum': revision['md5Checksum'],
        'fileSize': str(revision['size']),
        'downloadUrl': f'{request.host_url}download/{item["id"]}/{revision["id"]}',
    }


def serialize_item(item):
    root = ACCOUNTS[item['account']]['root']
    data = {
        'kind': 'drive#file', 'id': item['id'], 'title': item['title'], 'mimeType': item['mimeType'],
        'parents': [{'kind': 'drive#parentReference', 'id': parent, 'isRoot': parent == root}
                    for parent in item['parents']],
        'labels': {'trashed': item['trashed']},
        'createdDate': item['createdDate'], 'modifiedDate': item['modifiedDate'],
        'version': str(item['version']), 'etag': f'"{item["id"]}-{item["version"]}"',
        'userPermission': {'kind': 'drive#permission', 'id': 'me', 'type': 'user', 'role': 'owner'},
        'alternateLink': f'{request.host_url}file/{item["id"]}',
    }
    if item['mimeType'] != FOLDER_MIME_TYPE:
        latest = serialize_revision(item, item['revisions'][-1])
        data.update({key: latest[key] for key in ('fileSize', 'md5Checksum', 'downloadUrl', 'originalFilename')})
    return data


CLAUSE = re.compile(
    r"\s*(?:'(?P<parent>(?:[^'\\]|\\.)*)' in parents"
    r"|trashed = (?P<trashed>true|false)"
    r"|(?P<field>title|mimeType) (?P<op>=|!=) '(?P<value>(?:[^'\\]|\\.)*)')\s*(?:and\b|$)"
)


def unescape(value):
    return re.sub(r'\\(.)', r'\1', value)


def parse_query(query):
    """Parse the subset of the Drive v2 search syntax that RDM and WaterButler send."""
    conditions = []
    position = 0
    while position < len(query):
        match = CLAUSE.match(query, position)
        if match is None:
            abort(400, f'Unsupported query: {query[position:]}')
        if match['parent'] is not None:
            parent = unescape(match['parent'])
            conditions.append(lambda item, parent=parent: parent in item['parents'])
        elif match['trashed'] is not None:
            trashed = match['trashed'] == 'true'
            conditions.append(lambda item, trashed=trashed: item['trashed'] == trashed)
        else:
            field, value, equal = match['field'], unescape(match['value']), match['op'] == '='
            conditions.append(lambda item, field=field, value=value, equal=equal: (item[field] == value) == equal)
        position = match.end()
    return conditions


def search(account, query, parent=None):
    conditions = parse_query(query)
    if parent is not None:
        conditions.append(lambda item: parent in item['parents'])
    return [item for item in files.values()
            if item['account'] == account and all(condition(item) for condition in conditions)]


@app.get('/')
def home():
    return '<title>FakeGoogleDrive</title><h1>FakeGoogleDrive</h1>'


@app.route('/o/oauth2/auth', methods=['GET', 'POST'])
def authorize():
    if request.args['client_id'] != CLIENT_ID or request.args['redirect_uri'] != REDIRECT_URI:
        abort(400)
    if request.args['response_type'] != 'code':
        abort(400)
    if request.method == 'GET':
        return render_template_string(
            '<title>FakeGoogleDrive</title><h1>Choose an account</h1>'
            '<form method="post">{% for key, info in accounts.items() %}'
            '<button type="submit" name="account" value="{{key}}">{{info.name}}</button>'
            '{% endfor %}</form>', accounts=ACCOUNTS)
    account = request.form['account']
    if account not in ACCOUNTS:
        abort(400)
    code = secrets.token_urlsafe(32)
    with lock:
        codes[code] = account
    return redirect(REDIRECT_URI + '?' + urlencode({'state': request.args['state'], 'code': code}))


def authenticate_client():
    auth = request.authorization
    client_id, client_secret = (auth.username, auth.password) if auth else (
        request.form['client_id'], request.form['client_secret'])
    if client_id != CLIENT_ID or not secrets.compare_digest(client_secret, CLIENT_SECRET):
        abort(401)


def issue_tokens(account):
    access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    access_tokens[access] = account
    refresh_tokens[refresh] = account
    return jsonify(access_token=access, refresh_token=refresh, token_type='Bearer', expires_in=3600)


@app.post('/oauth2/v3/token')
def token():
    authenticate_client()
    grant_type = request.form['grant_type']
    with lock:
        if grant_type == 'authorization_code':
            if request.form['redirect_uri'] != REDIRECT_URI:
                abort(400)
            account = codes.pop(request.form['code'], None)
        elif grant_type == 'refresh_token':
            account = refresh_tokens.pop(request.form['refresh_token'], None)
        else:
            abort(400)
        if account is None:
            return jsonify(error='invalid_grant'), 400
        return issue_tokens(account)


@app.get('/oauth2/v3/userinfo')
def userinfo():
    account = access_tokens.get(request.args['access_token'])
    if account is None:
        abort(401)
    return jsonify(sub=ACCOUNTS[account]['sub'], name=ACCOUNTS[account]['name'])


@app.get('/drive/v2/about')
def about():
    account = account_of_request()
    return jsonify(kind='drive#about', name=ACCOUNTS[account]['name'], rootFolderId=ACCOUNTS[account]['root'])


@app.get('/drive/v2/files')
def list_files():
    account = account_of_request()
    with lock:
        items = [serialize_item(item) for item in search(account, request.args.get('q', ''))]
    return jsonify(kind='drive#fileList', items=items)


@app.get('/drive/v2/files/<item_id>/children')
def list_children(item_id):
    account = account_of_request()
    with lock:
        owned_item(account, item_id)
        items = search(account, request.args.get('q', ''), parent=item_id)
        return jsonify(kind='drive#childList', items=[{'kind': 'drive#childReference', 'id': item['id']} for item in items])


@app.get('/drive/v2/files/<item_id>')
def get_file(item_id):
    account = account_of_request()
    with lock:
        return jsonify(serialize_item(owned_item(account, item_id)))


@app.post('/drive/v2/files')
def create_folder():
    account = account_of_request()
    body = request.get_json()
    if body['mimeType'] != FOLDER_MIME_TYPE or len(body['parents']) != 1:
        abort(400)
    with lock:
        parent = owned_item(account, body['parents'][0]['id'])
        return jsonify(serialize_item(create_item(account, body['title'], FOLDER_MIME_TYPE, parent['id'])))


@app.patch('/drive/v2/files/<item_id>')
def move_file(item_id):
    account = account_of_request()
    body = request.get_json()
    if set(body) - {'parents', 'title'}:
        abort(400)
    with lock:
        item = owned_item(account, item_id)
        if 'parents' in body:
            item['parents'] = [owned_item(account, parent['id'])['id'] for parent in body['parents']]
        if 'title' in body:
            item['title'] = body['title']
        item['modifiedDate'] = now()
        item['version'] += 1
        return jsonify(serialize_item(item))


@app.put('/drive/v2/files/<item_id>')
def trash_file(item_id):
    account = account_of_request()
    body = request.get_json()
    if body != {'labels': {'trashed': 'true'}}:
        abort(400)
    with lock:
        item = owned_item(account, item_id)
        item['trashed'] = True
        item['version'] += 1
        return jsonify(serialize_item(item))


@app.post('/drive/v2/files/<item_id>/copy')
def copy_file(item_id):
    account = account_of_request()
    body = request.get_json()
    with lock:
        source = owned_item(account, item_id)
        if source['mimeType'] == FOLDER_MIME_TYPE or len(body['parents']) != 1:
            abort(400)
        parent = owned_item(account, body['parents'][0]['id'])
        copy = create_item(account, body['title'], source['mimeType'], parent['id'])
        copy['revisions'].append(dict(source['revisions'][-1], id=new_id('r'), modifiedDate=copy['modifiedDate'],
                                      originalFilename=body['title']))
        return jsonify(serialize_item(copy))


@app.get('/drive/v2/files/<item_id>/revisions')
def list_revisions(item_id):
    account = account_of_request()
    with lock:
        item = owned_item(account, item_id)
        return jsonify(kind='drive#revisionList', items=[serialize_revision(item, r) for r in item['revisions']])


def find_revision(item, revision_id):
    for revision in item['revisions']:
        if revision['id'] == revision_id:
            return revision
    abort(404)


@app.get('/drive/v2/files/<item_id>/revisions/<revision_id>')
def get_revision(item_id, revision_id):
    account = account_of_request()
    with lock:
        item = owned_item(account, item_id)
        return jsonify(serialize_revision(item, find_revision(item, revision_id)))


@app.get('/download/<item_id>/<revision_id>')
def download(item_id, revision_id):
    account = account_of_request()
    with lock:
        item = owned_item(account, item_id)
        revision = find_revision(item, revision_id)
    return send_file(revision['path'], mimetype=item['mimeType'], conditional=True)


@app.route('/upload/drive/v2/files', methods=['POST', 'PUT'], defaults={'item_id': None})
@app.route('/upload/drive/v2/files/<item_id>', methods=['POST', 'PUT'])
def upload(item_id):
    account = account_of_request()
    if request.args['uploadType'] != 'resumable':
        abort(400)
    upload_id = request.args.get('upload_id')
    if upload_id is None:
        return start_upload(account, item_id)
    return finish_upload(account, item_id, upload_id)


def start_upload(account, item_id):
    metadata = request.get_json()
    if len(metadata['parents']) != 1:
        abort(400)
    with lock:
        owned_item(account, metadata['parents'][0]['id'])
        if item_id is not None:
            owned_item(account, item_id)
        upload_id = secrets.token_urlsafe(24)
        uploads[upload_id] = {'account': account, 'item_id': item_id, 'metadata': metadata,
                              'size': int(request.headers['X-Upload-Content-Length'])}
    query = urlencode({'uploadType': 'resumable', 'upload_id': upload_id})
    location = f'{request.base_url}?{query}'
    return '', 200, {'Location': location}


def finish_upload(account, item_id, upload_id):
    with lock:
        pending = uploads.pop(upload_id, None)
    if pending is None or pending['account'] != account or pending['item_id'] != item_id:
        abort(404)
    revision_id = new_id('r')
    path = os.path.join(DATA_DIR, revision_id)
    digest, size = hashlib.md5(), 0
    with open(path, 'wb') as stream:
        while chunk := request.stream.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
            stream.write(chunk)
    if size != pending['size']:
        abort(400, f'Expected {pending["size"]} bytes, received {size}')
    metadata = pending['metadata']
    with lock:
        if item_id is None:
            mime_type = mimetypes.guess_type(metadata['title'])[0] or 'application/octet-stream'
            item = create_item(account, metadata['title'], mime_type, metadata['parents'][0]['id'])
        else:
            item = owned_item(account, item_id)
            item['version'] += 1
            item['modifiedDate'] = now()
        item['revisions'].append({'id': revision_id, 'path': path, 'size': size, 'md5Checksum': digest.hexdigest(),
                                  'modifiedDate': item['modifiedDate'], 'originalFilename': metadata['title']})
        return jsonify(serialize_item(item))


@app.errorhandler(400)
@app.errorhandler(401)
@app.errorhandler(404)
def error(exception):
    return jsonify(error={'code': exception.code, 'message': exception.description}), exception.code

