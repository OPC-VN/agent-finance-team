from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import stat
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

from finance_team.__main__ import main
from finance_team.analysis import analyze_fixture
from finance_team.report import render_memo
from finance_team.validation import parse_fixture

FIXTURE = Path(__file__).parent / 'fixtures' / 'valid.json'


class ReportTests(unittest.TestCase):
    def test_untrusted_input_roundtrips_inside_literal_fence(self):
        data = parse_fixture(FIXTURE.read_bytes())
        data['assumptions'] = ['Tiếng Việt https://example.test <img src=x> \\ path\n` `` ``` ````']
        data['finance']['evidence_id'] = '[link](https://example.test)\n<script>```</script>'
        original = deepcopy(data)
        memo = render_memo(data, analyze_fixture(data))
        match = re.search(r'(?m)^(`{3,})\n(.*?)\n\1\s*$', memo, re.S)
        self.assertIsNotNone(match)
        payload = match.group(2)
        self.assertEqual(json.loads(payload), original)
        self.assertGreater(len(match.group(1)), max(map(len, re.findall(r'`+', payload)), default=0))
        outside = memo[:match.start()] + memo[match.end():]
        for value in ('https://example.test', '<img', '<script>', '[link]'):
            self.assertNotIn(value, outside)
        self.assertIn('variance = actual − budget', outside)
        self.assertIn('20.00', outside)
        self.assertIn('needs_review', outside)
        self.assertEqual(data, original)

    def test_unknown_finance_is_visible(self):
        data = parse_fixture(FIXTURE.read_bytes())
        data['finance']['actual'] = None
        memo = render_memo(data, analyze_fixture(data))
        self.assertIn('missing_actual', memo)
        self.assertIn('unknown', memo)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='finance-team-tests-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.infile = self.root / 'input.json'
        self.outfile = self.root / 'memo.md'
        self.infile.write_bytes(FIXTURE.read_bytes())

    def run_cli(self, args):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def assert_error(self, args, error):
        self.assertEqual(self.run_cli(args), (2, '', error + '\n'))

    def test_success_and_existing_destination(self):
        self.assertEqual(self.run_cli([str(self.infile), str(self.outfile)]), (0, '', ''))
        previous = self.outfile.read_bytes()
        self.assertIn(b'20.00', previous)
        self.assert_error([str(self.infile), str(self.outfile)], 'OUTPUT_ERROR')
        self.assertEqual(self.outfile.read_bytes(), previous)

    def test_missing_and_extra_args(self):
        for args in ([], [str(self.infile)], ['a', 'b', 'c']):
            with self.subTest(args=args): self.assert_error(args, 'INPUT_ERROR')

    def test_bad_input_classifications_no_output(self):
        cases = [(b'\xff', 'INPUT_ERROR'), (b'{"a":1,"a":2}', 'INPUT_ERROR'),
                 (b'{"a":NaN}', 'INPUT_ERROR'), (b' ' * 1048577, 'INPUT_ERROR'),
                 (b'{"x":' + b'[' * 2000 + b'0' + b']' * 2000 + b'}', 'INPUT_ERROR'),
                 (b'{}', 'VALIDATION_ERROR')]
        for raw, error in cases:
            with self.subTest(error=error):
                self.infile.write_bytes(raw)
                self.assert_error([str(self.infile), str(self.outfile)], error)
                self.assertFalse(self.outfile.exists())

    def test_output_errors_and_same_input(self):
        for out in (self.infile, self.root / 'missing' / 'memo.md'):
            with self.subTest(out=out): self.assert_error([str(self.infile), str(out)], 'OUTPUT_ERROR')
        self.assertEqual(self.infile.read_bytes(), FIXTURE.read_bytes())

    def test_reads_at_most_limit_plus_one(self):
        import builtins
        real_open = builtins.open
        reads = []
        class Reader:
            def __init__(self, wrapped): self.wrapped = wrapped
            def __enter__(self): self.wrapped.__enter__(); return self
            def __exit__(self, *args): return self.wrapped.__exit__(*args)
            def read(self, size=-1): reads.append(size); return self.wrapped.read(size)
        def checked_open(path, mode='r', *args, **kwargs):
            result = real_open(path, mode, *args, **kwargs)
            return Reader(result) if mode == 'rb' else result
        with patch('builtins.open', side_effect=checked_open):
            self.assertEqual(self.run_cli([str(self.infile), str(self.outfile)]), (0, '', ''))
        self.assertEqual(reads, [1048577])

    def test_link_failure_cleans_temp_and_reports_output_error(self):
        with patch('finance_team.__main__.os.link', side_effect=OSError('PRIVATE')):
            self.assert_error([str(self.infile), str(self.outfile)], 'OUTPUT_ERROR')
        self.assertFalse(self.outfile.exists())
        self.assertEqual(list(self.root.glob('.finance-team-*.tmp-*')), [])

    def test_write_and_flush_errors_leave_no_destination(self):
        real_fdopen = os.fdopen
        for stage in ('write', 'flush'):
            class BrokenWriter:
                def __init__(self, target): self.target = target
                def __enter__(self): self.target.__enter__(); return self
                def __exit__(self, *args): return self.target.__exit__(*args)
                def write(self, data):
                    if stage == 'write': raise OSError('PRIVATE')
                    return self.target.write(data)
                def flush(self):
                    if stage == 'flush': raise OSError('PRIVATE')
                    return self.target.flush()
            with self.subTest(stage=stage), patch('finance_team.__main__.os.fdopen', side_effect=lambda *args: BrokenWriter(real_fdopen(*args))):
                self.assert_error([str(self.infile), str(self.outfile)], 'OUTPUT_ERROR')
                self.assertFalse(self.outfile.exists())
                self.assertFalse(list(self.root.glob('.finance-team-*.tmp-*')))

    def test_fdopen_failure_closes_descriptor_and_removes_temp(self):
        descriptors = []
        def broken_fdopen(fd, mode):
            descriptors.append(fd)
            raise OSError('PRIVATE')
        with patch('finance_team.__main__.os.fdopen', side_effect=broken_fdopen):
            self.assert_error([str(self.infile), str(self.outfile)], 'OUTPUT_ERROR')
        self.assertFalse(self.outfile.exists())
        self.assertFalse(list(self.root.glob('.finance-team-*.tmp-*')))
        with self.assertRaises(OSError): os.fstat(descriptors[0])

    def test_cleanup_failure_after_publish_keeps_both(self):
        with patch('finance_team.__main__.os.unlink', side_effect=OSError('PRIVATE')):
            self.assert_error([str(self.infile), str(self.outfile)], 'OUTPUT_PUBLISHED_CLEANUP_ERROR')
        self.assertTrue(self.outfile.exists())
        expected = render_memo(parse_fixture(FIXTURE.read_bytes()), analyze_fixture(parse_fixture(FIXTURE.read_bytes()))).encode('utf-8')
        self.assertEqual(self.outfile.read_bytes(), expected)
        temps = list(self.root.glob('.finance-team-*.tmp-*'))
        self.assertEqual(len(temps), 1)
        self.assertEqual(temps[0].read_bytes(), expected)

    def test_cleanup_failure_before_publish_leaves_temp_only(self):
        with patch('finance_team.__main__.os.link', side_effect=OSError('PRIVATE')), patch('finance_team.__main__.os.unlink', side_effect=OSError('PRIVATE')):
            code, stdout, stderr = self.run_cli([str(self.infile), str(self.outfile)])
        self.assertFalse(self.outfile.exists())
        temps = list(self.root.glob('.finance-team-*.tmp-*'))
        self.assertEqual(len(temps), 1)
        self.assertEqual((code, stdout), (2, ''))
        self.assertEqual(stderr, f'OUTPUT_ERROR: temporary file remains at "{temps[0]}"\n')

    def test_subprocess_and_concurrent_writers(self):
        cmd = [sys.executable, '-m', 'finance_team', str(self.infile), str(self.outfile)]
        first = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        second = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        outs = [first.communicate(timeout=20), second.communicate(timeout=20)]
        self.assertEqual(sorted([first.returncode, second.returncode]), [0, 2])
        self.assertEqual(sorted((out, err.splitlines()) for out, err in outs), [(b'', []), (b'', [b'OUTPUT_ERROR'])])
        expected = render_memo(parse_fixture(FIXTURE.read_bytes()), analyze_fixture(parse_fixture(FIXTURE.read_bytes()))).encode('utf-8')
        self.assertEqual(self.outfile.read_bytes(), expected)
        with self.assertRaises(AssertionError): self.assertEqual(expected[:215], expected)
        self.assertFalse(list(self.root.glob('.finance-team-*.tmp-*')))

    def test_nonlocal_paths_rejected_without_path_metadata_access(self):
        safe_input, safe_output = 'local-input.json', 'local-output.md'
        bad_paths = (r'\\server\share\fixture.json', r'\\?\UNC\server\share\x',
                     r'\\?\C:\x', r'\\.\C:\x')
        for bad in bad_paths:
            for args, code in (([bad, safe_output], 'INPUT_ERROR'),
                               ([safe_input, bad], 'OUTPUT_ERROR')):
                with self.subTest(path=bad, code=code), \
                     patch('finance_team.__main__.os.path.abspath', side_effect=AssertionError('abspath')) as abspath_call, \
                     patch('finance_team.__main__.os.lstat', side_effect=AssertionError('lstat')) as lstat_call, \
                     patch('finance_team.__main__.os.stat', side_effect=AssertionError('stat')) as stat_call, \
                     patch('finance_team.__main__.os.open', side_effect=AssertionError('os.open')) as os_open_call, \
                     patch('finance_team.__main__.os.link', side_effect=AssertionError('link')) as link_call, \
                     patch('builtins.open', side_effect=AssertionError('open')) as open_call:
                    self.assert_error(args, code)
                    abspath_call.assert_not_called()
                    lstat_call.assert_not_called()
                    stat_call.assert_not_called()
                    os_open_call.assert_not_called()
                    link_call.assert_not_called()
                    open_call.assert_not_called()

    def test_nonlocal_volume_after_normalization_rejected_without_metadata_access(self):
        import ctypes
        good = {'in.json': r'C:\local\in.json', 'out.md': r'C:\local\out.md'}
        volume = r'\Device\HarddiskVolume3'
        # (normalized result of a relative argument, drive type, DOS device target)
        cases = ((r'\\server\share\work\x', 3, volume),
                 (r'\\?\C:\work\x', 3, volume),
                 (r'Z:\work\x', 4, volume),
                 (r'Y:\work\x', 0, volume),
                 (r'S:\work\x', 3, r'\??\C:\real\folder'),
                 (r'M:\work\x', 3, r'\Device\Mup\server\share'),
                 (r'Q:\work\x', 3, ''))
        for bad, drive_type, target in cases:
            for side, code in (('in.json', 'INPUT_ERROR'), ('out.md', 'OUTPUT_ERROR')):
                mapping = dict(good, **{side: bad})
                def drive(root):
                    return 3 if root.upper().startswith('C:') else drive_type
                def query(name, buffer, size):
                    value = volume if name.upper() == 'C:' else target
                    buffer.value = value
                    return len(value) + 1 if value else 0
                with self.subTest(path=bad, code=code), \
                     patch('finance_team.__main__.os.path.abspath', side_effect=lambda raw: mapping[raw]), \
                     patch.object(ctypes.windll.kernel32, 'GetDriveTypeW', side_effect=drive), \
                     patch.object(ctypes.windll.kernel32, 'QueryDosDeviceW', side_effect=query), \
                     patch('finance_team.__main__.os.lstat', side_effect=AssertionError('lstat')) as lstat_call, \
                     patch('finance_team.__main__.os.stat', side_effect=AssertionError('stat')) as stat_call, \
                     patch('finance_team.__main__.os.open', side_effect=AssertionError('os.open')) as os_open_call, \
                     patch('finance_team.__main__.os.link', side_effect=AssertionError('link')) as link_call, \
                     patch('finance_team.__main__.tempfile.mkstemp', side_effect=AssertionError('mkstemp')) as mkstemp_call, \
                     patch('builtins.open', side_effect=AssertionError('open')) as open_call:
                    self.assert_error(['in.json', 'out.md'], code)
                    lstat_call.assert_not_called()
                    stat_call.assert_not_called()
                    os_open_call.assert_not_called()
                    link_call.assert_not_called()
                    mkstemp_call.assert_not_called()
                    open_call.assert_not_called()

    def test_reparse_ancestor_prevents_descendant_metadata(self):
        parent = self.root / 'via'
        parent.mkdir()
        child = parent / 'input.json'
        child.write_bytes(self.infile.read_bytes())
        real_lstat = os.lstat
        seen = []
        def fake(path):
            seen.append(Path(path))
            if Path(path) == parent:
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
            return real_lstat(path)
        with patch('finance_team.__main__.os.lstat', side_effect=fake):
            self.assert_error([str(child), str(self.outfile)], 'INPUT_ERROR')
        self.assertIn(parent, seen)
        self.assertNotIn(child, seen)

    def test_parent_components_rejected_before_normalization(self):
        cases = [(self.root / 'via' / '..' / 'input.json', self.outfile, 'INPUT_ERROR'),
                 (self.infile, self.root / 'via' / '..' / 'out.md', 'OUTPUT_ERROR'),
                 (self.infile, self.root / 'missing' / '..' / 'out.md', 'OUTPUT_ERROR')]
        for source, output, error in cases:
            with self.subTest(source=source, output=output):
                self.assert_error([str(source), str(output)], error)
                self.assertFalse((self.root / 'out.md').exists())
        self.assertEqual(self.infile.read_bytes(), FIXTURE.read_bytes())

    def test_ntfs_stream_rejected_without_side_effects(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        self.assert_error([str(self.root / 'input.json:stream'), str(self.outfile)], 'INPUT_ERROR')
        self.assert_error([str(self.infile), str(self.root / 'memo.md:stream')], 'OUTPUT_ERROR')
        self.assert_error([str(self.infile), 'C:relative.md'], 'OUTPUT_ERROR')
        after = {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        self.assertEqual(after, before)

    def test_case_and_relative_input_aliases_preserve_input(self):
        before = self.infile.read_bytes()
        self.assert_error([str(self.infile), str(self.infile).upper()], 'OUTPUT_ERROR')
        cwd = os.getcwd()
        try:
            os.chdir(self.root)
            self.assert_error(['input.json', '.\\input.json'], 'OUTPUT_ERROR')
        finally:
            os.chdir(cwd)
        self.assertEqual(self.infile.read_bytes(), before)

    def test_hardlink_output_is_rejected(self):
        hard = self.root / 'hard.json'
        os.link(self.infile, hard)
        self.assert_error([str(self.infile), str(hard)], 'OUTPUT_ERROR')

    def test_symlink_and_reparse_metadata_are_rejected(self):
        real_lstat = os.lstat
        for flagged_path, mode, attrs, expected in (
            (self.infile, stat.S_IFLNK, 0, 'INPUT_ERROR'),
            (self.infile, stat.S_IFREG, 0x400, 'INPUT_ERROR'),
            (self.root, stat.S_IFDIR, 0x400, 'INPUT_ERROR'),
        ):
            def fake_lstat(path):
                if Path(path) == flagged_path:
                    return SimpleNamespace(st_mode=mode, st_file_attributes=attrs)
                return real_lstat(path)
            with self.subTest(path=flagged_path, mode=mode, attrs=attrs), patch('finance_team.__main__.os.lstat', side_effect=fake_lstat):
                self.assert_error([str(self.infile), str(self.outfile)], expected)
        outdir = self.root / 'outdir'
        outdir.mkdir()
        def flagged_output(path):
            if Path(path) == outdir:
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
            return real_lstat(path)
        with patch('finance_team.__main__.os.lstat', side_effect=flagged_output):
            self.assert_error([str(self.infile), str(outdir / 'out.md')], 'OUTPUT_ERROR')


if __name__ == '__main__': unittest.main()
