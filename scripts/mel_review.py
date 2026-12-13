"""Print a candidate layer lock. Never change a mapping, anchor or report."""
import argparse
import json

from mel_inventory import ROOT, DOC, LANGS, load, sha


def candidate(language):
    folder = ROOT / DOC / language
    paths = set()
    mappings = {}
    for file in sorted(folder.glob('*.json')):
        if file.name == 'review.json':
            continue
        mappings[file.name] = sha(file.read_bytes())
        for row in load(file).values():
            for entry in (row, row.get('owner', {})):
                for field in ('public', 'dispatch', 'test'):
                    if field in entry:
                        paths.add(entry[field])
    # Include conversion and owner helpers, not just entry points. Keep the
    # existing IR review independent. Do not freeze unrelated tests or builds.
    patterns = {
        'native': ('native/src/rf*cpp', 'native/src/internal/rf*.hpp'),
        'ada': ('ada/src/ams-mel-rf*.ad?',),
        'rust': ('rust/ams-mel-ir/src/**/*.rs', 'rust/ams-mel-rf/src/**/*.rs',
                 'rust/ams-mel-common/src/**/*.rs'),
        'python': ('python/ams_mel/*.py',),
    }
    for pattern in patterns[language]:
        paths.update(str(p.relative_to(ROOT)) for p in ROOT.glob(pattern)
                     if 'test' not in p.parts and p.name not in ('_native.py', '_ffi.py'))
    return dict(mappings=mappings, sources={p: sha((ROOT / p).read_bytes()) for p in sorted(paths)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('language', choices=LANGS)
    print(json.dumps(candidate(parser.parse_args().language), indent=2))
