import importlib.util
import pathlib
import unittest

path = pathlib.Path(__file__).parents[1] / 'v1' / 'validate.py'
spec = importlib.util.spec_from_file_location('validator', path)
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

DIGEST = 'sha256:' + '0' * 64


def broadcast_record(revisions):
    return {
        'canonical_version': 'canonical/1.4',
        'identity_layer': 'upstream_id',
        'upstream_id': '9001',
        'account': {'user_id': '111', 'username': 'example', 'nickname': '示例'},
        'url': 'https://www.douban.com/topic/7001/?_spm_id=example&_dtcc=1',
        'revisions': revisions,
    }


def make_fields(**over):
    base = {
        'posted_at': {
            'raw': '2026-10-15 21:48:00',
            'iso': '2026-10-15T21:48:00+08:00',
            'precision': 'second',
            'timezone_assumption': 'Asia/Shanghai',
        },
        'title': None,
        'text': '完整长广播第一段\n\n第二段见链接',
        'text_parts': [
            {'text': '完整长广播第一段\n\n第二段见'},
            {'text': '链接', 'url': 'https://example.org/post'},
        ],
        'action': '说',
        'action_parts': None,
        'visibility': 'public',
        'status': None,
        'rating': None,
        'target_type': None,
        'target_id': None,
        'target_title': None,
        'images': ['https://img3.doubanio.com/view/group_topic/l/public/p1.jpg'],
        'text_truncated': False,
        'full_text_url': 'https://www.douban.com/topic/7001/?_spm_id=example&_dtcc=1',
    }
    base.update(over)
    return base


def make_digests(fields):
    return {k: (None if val is None else DIGEST) for k, val in fields.items()}


class BroadcastDetailContract(unittest.TestCase):
    def validate_record(self, rec):
        errors = []
        v.check(rec, v.load('broadcast.schema.json'), 'broadcast.schema.json', '$', errors, set())
        v.check_digest_coverage(rec, 'broadcast.schema.json', errors)
        return errors

    def test_completed_personal_topic_with_omitted_fields_and_edit_revision(self):
        f_trunc = make_fields(text='截断开头...', text_parts=None, images=[], text_truncated=True)
        f_full_v1 = make_fields()
        f_full_v2 = make_fields(text='编辑后的完整长广播', text_parts=None)
        rec = broadcast_record([
            {
                'parser_version': 'doubak-data-parser/0.19.0',
                'first_observed_at': '2026-10-15T22:00:00+08:00',
                'last_observed_at': '2026-10-15T22:00:00+08:00',
                'fields': f_trunc,
                'digests': make_digests(f_trunc),
                'observations': [{
                    'bundle_id': '20261015T140000Z-aaaaaa',
                    'capture_ids': ['20261015T140000Z-aaaaaa#000001'],
                    'observed_at': '2026-10-15T22:00:00+08:00',
                    'absence_authority': 'none',
                    'surface': 'html',
                }],
            },
            {
                'parser_version': 'doubak-data-parser/0.19.0',
                'first_observed_at': '2026-10-15T22:01:00+08:00',
                'last_observed_at': '2026-10-16T22:00:00+08:00',
                'fields': f_full_v1,
                'digests': make_digests(f_full_v1),
                'observations': [
                    {
                        'bundle_id': '20261015T140000Z-aaaaaa',
                        'capture_ids': ['20261015T140000Z-aaaaaa#000002'],
                        'observed_at': '2026-10-15T22:01:00+08:00',
                        'absence_authority': 'none',
                        'surface': 'html',
                        'omitted_fields': ['posted_at', 'action', 'action_parts', 'visibility', 'status', 'rating', 'target_type', 'target_id', 'target_title', 'full_text_url'],
                    },
                    {
                        'bundle_id': '20261016T140000Z-bbbbbb',
                        'capture_ids': ['20261016T140000Z-bbbbbb#000001'],
                        'observed_at': '2026-10-16T22:00:00+08:00',
                        'absence_authority': 'none',
                        'surface': 'html',
                        'omitted_fields': ['text', 'text_parts', 'text_truncated'],
                    },
                ],
            },
            {
                'parser_version': 'doubak-data-parser/0.19.0',
                'first_observed_at': '2026-10-17T22:00:00+08:00',
                'last_observed_at': '2026-10-17T22:00:00+08:00',
                'fields': f_full_v2,
                'digests': make_digests(f_full_v2),
                'observations': [{
                    'bundle_id': '20261017T140000Z-cccccc',
                    'capture_ids': ['20261017T140000Z-cccccc#000002'],
                    'observed_at': '2026-10-17T22:00:00+08:00',
                    'absence_authority': 'none',
                    'surface': 'html',
                    'omitted_fields': ['posted_at', 'action', 'action_parts', 'visibility', 'status', 'rating', 'target_type', 'target_id', 'target_title', 'full_text_url'],
                }],
            },
        ])
        self.assertEqual(self.validate_record(rec), [])

    def test_malformed_text_parts_rejected(self):
        bad_fields = make_fields(text_parts=[{'url': 'https://example.org/missing-text'}])
        rec = broadcast_record([{
            'parser_version': 'doubak-data-parser/0.19.0',
            'first_observed_at': '2026-10-15T22:00:00+08:00',
            'last_observed_at': '2026-10-15T22:00:00+08:00',
            'fields': bad_fields,
            'digests': make_digests(bad_fields),
            'observations': [{
                'bundle_id': '20261015T140000Z-aaaaaa',
                'capture_ids': ['20261015T140000Z-aaaaaa#000001'],
                'observed_at': '2026-10-15T22:00:00+08:00',
                'absence_authority': 'none',
                'surface': 'html',
            }],
        }])
        self.assertTrue(self.validate_record(rec))


if __name__ == '__main__':
    unittest.main()
