from copy import deepcopy
import json
from pathlib import Path
import unittest

from finance_team.validation import ParseError, ValidationError, parse_fixture, validate_fixture

FIXTURE = Path(__file__).parent / 'fixtures' / 'valid.json'

class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.raw = FIXTURE.read_bytes()
        self.data = json.loads(self.raw)

    def invalid(self, data):
        with self.assertRaises(ValidationError) as error:
            validate_fixture(data)
        self.assertNotIn('SENSITIVE_PAYLOAD', str(error.exception))

    def test_fixture_roundtrips_without_mutation(self):
        before = deepcopy(self.data)
        self.assertEqual(parse_fixture(self.raw), before)
        self.assertEqual(validate_fixture(self.data), before)
        self.assertEqual(self.data, before)

    def test_missing_key_differs_from_nullable_key(self):
        self.data['finance']['actual'] = None
        self.assertIsNone(validate_fixture(self.data)['finance']['actual'])
        del self.data['finance']['actual']
        self.invalid(self.data)

    def test_closed_objects_reject_extra_keys(self):
        for path in ((), ('finance',)):
            with self.subTest(path=path):
                data = deepcopy(self.data)
                obj = data
                for key in path: obj = obj[key]
                obj['extra'] = 'SENSITIVE_PAYLOAD'
                self.invalid(data)

    def test_wrong_root_types_and_required_strings(self):
        for value in (None, [], 1, 'SENSITIVE_PAYLOAD'):
            with self.subTest(value=value): self.invalid(value)
        for group, key in ((self.data['finance'], 'actual_period'), (self.data['finance'], 'evidence_id')):
            original = group[key]
            for value in ('', ' \t', None, 123):
                group[key] = value
                self.invalid(self.data)
            group[key] = original

    def test_version_is_closed(self):
        self.data['schema_version'] = 'other'
        self.invalid(self.data)


    def test_dates_require_ascii_iso_calendar(self):
        for value in ('20261107', '2026-W45-6', '2026-11-07T00:00:00', '２０２６-11-07', '2026-02-29', '', ' 2026-11-07', None):
            with self.subTest(value=value):
                self.data['as_of'] = value
                self.invalid(self.data)
        self.data['as_of'] = '2024-02-29'
        self.assertEqual(validate_fixture(self.data), self.data)

    def test_decimal_grammar_and_number_types(self):
        f = self.data['finance']
        for valid in (None, '0', '-0', '0001.20', '-999999999999999999.99'):
            f['actual'] = valid
            self.assertEqual(validate_fixture(self.data), self.data)
        for invalid in (1, 1.2, True, '+1', '1e2', ' 1', '1.', '.1', '1.234', '1234567890123456789', 'NaN', '١'):
            with self.subTest(value=invalid): f['actual'] = invalid; self.invalid(self.data)


    def test_array_boundaries_and_element_types(self):
        self.data['assumptions'] = ['a'] * 100
        self.assertEqual(validate_fixture(self.data), self.data)
        self.data['assumptions'].append('a')
        self.invalid(self.data)
        self.data['assumptions'] = [None]
        self.invalid(self.data)

    def test_unicode_text_and_id_boundaries(self):
        self.data['assumptions'] = ['ế' * 2000]
        self.data['finance']['evidence_id'] = '😀' * 128
        self.assertEqual(validate_fixture(self.data), self.data)
        self.data['assumptions'] = ['ế' * 2001]
        self.invalid(self.data)
        self.data['assumptions'] = []
        self.data['finance']['evidence_id'] = '😀' * 129
        self.invalid(self.data)

    def test_rejects_bad_json_and_utf8_without_leaking_payload(self):
        for raw in (b'\xff', b'{"SENSITIVE_PAYLOAD":', b'NaN', b'Infinity', b'-Infinity', b'{} trailing'):
            with self.subTest(raw=raw):
                with self.assertRaises(ParseError) as error: parse_fixture(raw)
                self.assertNotIn('SENSITIVE_PAYLOAD', str(error.exception))

    def test_duplicate_keys_rejected_at_every_level(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":{"b":1,"b":2}}', b'{"a":[{"b":1,"b":2}]}'):
            with self.subTest(raw=raw):
                with self.assertRaises(ParseError): parse_fixture(raw)

    def test_size_boundary_before_parse(self):
        raw = self.raw + b' ' * (1048576 - len(self.raw))
        self.assertEqual(parse_fixture(raw), self.data)
        with self.assertRaises(ParseError): parse_fixture(raw + b' ')

    def test_depth_boundary_and_extreme_recursion(self):
        # Root object is level 1, including all arrays and objects.
        def nested(level): return b'{"x":' + b'[' * (level-1) + b'0' + b']' * (level-1) + b'}'
        with self.assertRaises(ValidationError): parse_fixture(nested(10))
        with self.assertRaises(ParseError): parse_fixture(nested(11))
        with self.assertRaises(ParseError): parse_fixture(nested(2000))

    def test_json_integer_size_does_not_change_schema_error(self):
        marker = b'"actual": "120.00"'
        self.assertIn(marker, self.raw)
        for digits in (1, 4300, 4301, 16000):
            raw = self.raw.replace(marker, b'"actual": ' + b'9' * digits)
            with self.subTest(digits=digits):
                with self.assertRaises(ValidationError):
                    parse_fixture(raw)

    def test_bad_json_takes_priority_over_large_integer_type(self):
        number = b'9' * 16000
        for raw in (b'{"x":' + number + b',}',
                    b'{"x":' + number + b',"x":1}',
                    b'{"x":' + b'[' * 10 + number + b']' * 10 + b'}'):
            with self.subTest(length=len(raw)):
                with self.assertRaises(ParseError):
                    parse_fixture(raw)

    def test_non_bytes_rejected_as_parse_error(self):
        with self.assertRaises(ParseError): parse_fixture('not bytes')

if __name__ == '__main__': unittest.main()
