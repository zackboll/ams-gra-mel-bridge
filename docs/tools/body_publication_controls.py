"""Exercise the actual artifact verifier and live transport on isolated output."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import threading

import docs_ci as ci
import build_enhanced_site as p
import source_epoch as epoch


def exercise_artifact(root, context, directory, manifest, prefix):
    pristine = directory / 'pristine/api/gnatdoc.css'
    body = next((directory / 'ada-qualified/api/source').rglob('*.adb.html'))
    metadata = directory / 'ada-qualified/api/presentation.json'
    records = []
    raw_manifest = (directory / 'manifest.json').read_bytes()
    raw_metadata = metadata.read_bytes()
    published_metadata = directory / 'published/api/presentation.json'

    def serialize(data):
        return (json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + '\n').encode()

    def reject(label, reason, *, path=None, replacement=None, deployment=False):
        changes = {}
        if path is not None:
            changes[path] = path.read_bytes() if path.exists() else None
        if path is not None and path.is_relative_to(directory / 'ada-qualified'):
            relative = path.relative_to(directory / 'ada-qualified')
            published = directory / 'published' / relative
            changes[published] = published.read_bytes() if published.exists() else None
            if path != metadata:
                data = json.loads(raw_metadata)
                name = relative.as_posix()
                if replacement is None:
                    data['output_sha256'].pop(name)
                else:
                    data['output_sha256'][name] = p.sha(replacement)
                metadata.write_bytes(serialize(data))
                published_metadata.write_bytes(serialize(data))
        try:
            for target in changes:
                if replacement is None:
                    target.unlink()
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(replacement)
            files = p.files(directory)
            files.pop('manifest.json')
            resealed = dict(manifest, payload=p.hashes(files))
            ci.write(directory / 'manifest.json', resealed)
            try:
                ci.verify(root, directory, p.sha(epoch.canonical(resealed)), deployment=deployment, prefix=prefix)
            except ValueError as error:
                p.require(reason in str(error), 'wrong artifact rejection: ' + label + ': ' + str(error))
            else:
                raise ValueError('production artifact mutation accepted: ' + label)
            records.append(dict(control=label, rejected_for=reason))
        finally:
            for target, before in changes.items():
                if before is None:
                    target.unlink()
                else:
                    target.write_bytes(before)
            (directory / 'manifest.json').write_bytes(raw_manifest)
            metadata.write_bytes(raw_metadata)
            published_metadata.write_bytes(raw_metadata)

    p.require(not ci.main_push(context), 'production controls must never run with deployment authority')
    reject('deployment admission from qualification', 'only same-run main pushes', deployment=True)
    reject('resealed altered pristine native', 'pristine native HTML/CSS mismatch', path=pristine,
           replacement=pristine.read_bytes() + b'\n/* mutation */\n')
    reject('resealed missing implementation', 'source-page inventory mismatch', path=body)
    reject('resealed unexpected implementation', 'source-page inventory mismatch',
           path=body.with_name('unexpected.adb.html'), replacement=body.read_bytes())
    reject('resealed active implementation', 'approved text/markup', path=body,
           replacement=body.read_bytes().replace(b'</code>', b'<img src="https://example.invalid/x"></code>', 1))
    native = next(path for path in sorted((directory / 'ada-qualified/api').glob('*.html'))
                  if b'<h1>AMS.MEL.IR.Scheduling.Commands</h1>' in path.read_bytes())
    original = native.read_bytes()
    positions = list(re.finditer(rb'(#L)([0-9]+)(">View body</a>)', original))
    p.require(len(positions) > 1, 'missing package/operation body destinations for mutation')
    first, second = positions[:2]
    reject('resealed wrong existing operation line', 'declaration source destination', path=native,
           replacement=original[:second.start(2)] + first[2] + original[second.end(2):])
    data = json.loads(raw_metadata)
    data['source_view']['native_evidence']['native_manifest_sha256'] = 'f' * 64
    reject('resealed forged source/native ledger', 'source/renderer manifest mismatch', path=metadata,
           replacement=serialize(data))
    return records


class Quiet(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript',
                      '.woff2': 'font/woff2', '.md': 'text/plain', '': 'application/octet-stream'}

    def log_message(self, *args):
        pass


@contextmanager
def serve(site, workspace):
    # Keep the same transport and repository-prefix checks as Pages.
    (workspace / 'candidate').symlink_to(site.absolute(), target_is_directory=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=str(workspace))) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/candidate/'
        finally:
            server.shutdown()
            thread.join()


def local_http(directory, expected_pages, evidence):
    import tempfile
    with tempfile.TemporaryDirectory(prefix='mel-docs-http-') as temp:
        with serve(directory / 'published', Path(temp)) as base:
            ci.live(directory, base, evidence, source_pages=expected_pages, loopback=True, attempts_limit=1)
