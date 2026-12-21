"""Run the synthetic offline memo pipeline with exclusive publication."""

import ctypes
import ntpath
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

from .analysis import analyze_fixture
from .report import render_memo
from .validation import MAX_BYTES, ValidationError, parse_fixture


def _path_without_links(path: Path) -> None:
    """Reject symbolic links and Windows reparse points in existing components."""
    for component in (*reversed(path.parents), path):
        info = os.lstat(component)
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400):
            raise OSError('Unsupported path')


def _validate_local_path(raw: str) -> None:
    """Reject nonlocal, device, stream and parent traversal forms lexically."""
    normalized = raw.replace('/', '\\')
    if normalized.startswith('\\\\') or '..' in normalized.split('\\'):
        raise ValueError('Unsupported path')
    drive, tail = ntpath.splitdrive(normalized)
    if drive and (len(drive) != 2 or not drive[0].isascii() or
                  not drive[0].isalpha() or drive[1] != ':' or not tail.startswith('\\')):
        raise ValueError('Unsupported path')
    if ':' in tail:
        raise ValueError('Unsupported path')


_LOCAL_DRIVE_TYPES = (2, 3, 5, 6)  # removable, fixed, CD-ROM, RAM disk


def _validate_local_volume(path: Path) -> None:
    """Reject network, subst and unknown volumes after normalization, before metadata access."""
    if os.name != 'nt':
        return
    drive, tail = ntpath.splitdrive(str(path))
    if not re.fullmatch(r'[A-Za-z]:', drive) or ':' in tail:
        raise ValueError('Unsupported path')
    kernel32 = ctypes.windll.kernel32
    if kernel32.GetDriveTypeW(drive + '\\') not in _LOCAL_DRIVE_TYPES:
        raise ValueError('Unsupported path')
    target = ctypes.create_unicode_buffer(32768)
    if not kernel32.QueryDosDeviceW(drive, target, len(target)):
        raise ValueError('Unsupported path')
    if not re.fullmatch(r'\\Device\\HarddiskVolume[0-9]+', target.value, re.IGNORECASE):
        raise ValueError('Unsupported path')


def _error(code: str) -> int:
    print(code, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        return _error('INPUT_ERROR')
    try:
        _validate_local_path(args[0])
    except ValueError:
        return _error('INPUT_ERROR')
    try:
        _validate_local_path(args[1])
    except ValueError:
        return _error('OUTPUT_ERROR')
    try:
        input_path = Path(os.path.abspath(args[0]))
        _validate_local_volume(input_path)
    except (OSError, ValueError):
        return _error('INPUT_ERROR')
    try:
        output_path = Path(os.path.abspath(args[1]))
        _validate_local_volume(output_path)
    except (OSError, ValueError):
        return _error('OUTPUT_ERROR')
    try:
        _path_without_links(input_path)
        if not stat.S_ISREG(os.stat(input_path).st_mode):
            raise OSError('Invalid input file')
        with open(input_path, 'rb') as source:
            raw = source.read(MAX_BYTES + 1)
        data = parse_fixture(raw)
    except (OSError, ValueError, RecursionError) as exc:
        return _error('VALIDATION_ERROR' if isinstance(exc, ValidationError) else 'INPUT_ERROR')

    try:
        _path_without_links(output_path.parent)
        if not output_path.parent.is_dir() or os.path.lexists(output_path):
            raise OSError('Invalid output path')
        memo = render_memo(data, analyze_fixture(data))
        encoded = memo.encode('utf-8')
        fd, temporary = tempfile.mkstemp(prefix=f'.finance-team-{output_path.name}.tmp-', dir=output_path.parent)
    except (OSError, ValueError):
        return _error('OUTPUT_ERROR')

    published = False
    try:
        try:
            target = os.fdopen(fd, 'wb')
        except OSError:
            os.close(fd)
            raise
        with target:
            target.write(encoded)
            target.flush()
        os.link(temporary, output_path)
        published = True
    except OSError:
        try:
            Path(temporary).unlink(missing_ok=True)
        except OSError:
            return _error(f'OUTPUT_ERROR: temporary file remains at "{temporary}"')
        return _error('OUTPUT_ERROR')
    try:
        os.unlink(temporary)
    except OSError:
        return _error('OUTPUT_PUBLISHED_CLEANUP_ERROR' if published else 'OUTPUT_ERROR')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
