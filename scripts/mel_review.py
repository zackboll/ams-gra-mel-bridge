"""Print a candidate layer lock. Never change a mapping, anchor or report."""
import argparse
import json

from mel_inventory import ROOT, DOC, LANGS, load, sha


def candidate(language, root=ROOT):
    folder = root / DOC / language
    helpers = folder / 'helpers.json'
    paths = set(load(helpers))
    mappings = {'helpers.json': sha(helpers.read_bytes())}
    for file in sorted(folder.glob('*.json')):
        if file.name in ('review.json', 'helpers.json'):
            continue
        mappings[file.name] = sha(file.read_bytes())
        for row in load(file).values():
            for entry in (row, row.get('owner', {})):
                for field in ('public', 'dispatch', 'test', 'conversion'):
                    if field in entry:
                        paths.add(entry[field])
    # IR source_sha256 is historical. Seal the current referenced paths here.
    if language in ('native', 'ada'):
        review = load(root / 'docs/reference/irmel-reviewed-bindings.json')
        for entry in review['types'] + review['operations']:
            paths.update(t['path'] for t in entry['tests'] if t['path'].startswith(language+'/'))
            for source in entry[language]:
                paths.add(source['path'])
                if language == 'ada':
                    paths.add(source['path'][:-1]+'b')
    for p in paths:
        target = root / p
        if target.resolve() != target or not target.is_relative_to(root / language):
            raise ValueError('invalid review path: '+p)
    return dict(mappings=mappings, sources={p: sha((root / p).read_bytes()) for p in sorted(paths)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('language', choices=LANGS)
    print(json.dumps(candidate(parser.parse_args().language), indent=2))
