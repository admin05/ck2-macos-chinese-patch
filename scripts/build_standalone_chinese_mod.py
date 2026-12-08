#!/usr/bin/env python3
"""Package the macOS overlay and its community mods for local testing."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from build_extended_runtime import reencode_localisation
from build_gameplay_localisation import GAMEPLAY_CSV, POPUP_CSV


ROOT = Path(__file__).resolve().parents[1]
COMMUNITY = ROOT / 'third_party/ck2-chinese'
BASE = COMMUNITY / 'base/ck2_chinese.zip'
SUPPLEMENT = COMMUNITY / 'supplement/ck2_chinese_sup.zip'
GUI_FIX = COMMUNITY / 'gui-fix/chinese_gui_fix_3.zip'
DEFAULT_OVERLAY = ROOT / 'native/prebuilt/gameplay-ui-test'
DEFAULT_OUTPUT = ROOT / 'native/build/workshop-standalone'
MOD_STEM = 'ck2_chinese_ui_standalone'
HOOK = 'libck2_extended_hook.dylib'
WRAPPER = ROOT / 'scripts/steam_ck2_wide_wrapper.sh'
DESCRIPTOR = (
    'name="CK2 Chinese UI (Standalone)"\n'
    f'archive="mod/{MOD_STEM}.zip"\n'
    'tags={ Translation }\n'
).encode('ascii')


def localisation_records(data):
    # Latin-1 round trips the byte-encoded Chinese. Preserve the original CSV
    # records, including their line endings and quoting.
    lines = io.StringIO(data.decode('latin-1'), newline='').readlines()
    reader = csv.reader(lines, delimiter=';')
    start = 0
    for row in reader:
        end = reader.line_num
        key = row[0] if len(row) >= 2 and not row[0].startswith('#') else None
        yield key, ''.join(lines[start:end]).encode('latin-1')
        start = end


def build(overlay_dir: Path, output: Path):
    if output.exists():
        raise FileExistsError(f'Choose a new output directory: {output}')
    overlay = overlay_dir / 'ck2_chinese_wide_experiment.zip'
    with ZipFile(overlay) as source:
        override_keys = {
            key for member in (POPUP_CSV, GAMEPLAY_CSV)
            for key, _ in localisation_records(source.read(member)) if key
        }

    files = {}
    for source_path in (BASE, SUPPLEMENT, GUI_FIX, overlay):
        with ZipFile(source_path) as source:
            for member in source.infolist():
                name = member.filename
                if member.is_dir() or name in ('descriptor.mod', 'thumb.jpg'):
                    continue
                data = source.read(member)
                if source_path == BASE and name.startswith('localisation/') and name.endswith('.csv'):
                    data = b''.join(raw for key, raw in localisation_records(data) if key not in override_keys)
                    data = reencode_localisation(data)
                if source_path == GUI_FIX and name == 'contributors.txt':
                    name = 'contributors_gui_fix.txt'
                if source_path == overlay and name == GAMEPLAY_CSV:
                    # Keep popup entries first while loading gameplay overrides
                    # ahead of vanilla and community CSVs.
                    name = 'localisation/01_ck2_gameplay_ui.csv'
                files[name] = data  # Later layers win for matching paths.
    files['descriptor.mod'] = DESCRIPTOR

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / MOD_STEM
        staged.mkdir()
        archive = staged / f'{MOD_STEM}.zip'
        with ZipFile(archive, 'w') as target:
            for name, data in sorted(files.items()):
                target.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
        descriptor = staged / f'{MOD_STEM}.mod'
        descriptor.write_bytes(DESCRIPTOR)
        hook = staged / HOOK
        shutil.copy2(overlay_dir / HOOK, hook)
        wrapper = staged / WRAPPER.name
        shutil.copy2(WRAPPER, wrapper)
        checksums = []
        for path in (archive, descriptor, hook, wrapper):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            checksums.append(f'{digest}  {path.name}\n')
        (staged / 'SHA256SUMS').write_text(''.join(checksums), encoding='ascii')
        staged.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--overlay-dir', type=Path, default=DEFAULT_OVERLAY)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        build(args.overlay_dir, args.output)
    except (OSError, KeyError, ValueError, csv.Error) as error:
        parser.exit(1, f'{error}\n')
    print(f'Built standalone CK2 Chinese UI in {args.output}')


if __name__ == '__main__':
    main()
