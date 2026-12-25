import json
from pathlib import Path
import tempfile
import unittest
from audit import inspect_page,run,load_group

ROOT=Path(__file__).parent.parent
def link(language,url):return '<link rel="alternate" hreflang="'+language+'" href="'+url+'">'

class AlternateTests(unittest.TestCase):
    def test_well_formed_head_declarations(self):
        rows,eligible,issues=inspect_page('<head>'+link('en','https://example.test/en')+'</head>')
        self.assertEqual(eligible,{'en':'https://example.test/en'});self.assertFalse(issues)
    def test_relative_href_not_resolved_or_accepted(self):
        _,eligible,issues=inspect_page('<head>'+link('en','/en')+'</head>')
        self.assertFalse(eligible);self.assertEqual(issues[0]['reason'],'non_absolute_or_unsupported_href')
    def test_valueless_attributes_do_not_crash(self):
        _,eligible,issues=inspect_page('<head><link rel hreflang><link rel="alternate" hreflang href></head>')
        self.assertFalse(eligible);self.assertTrue(issues)
    def test_duplicate_code_is_ambiguous_even_same_url(self):
        _,eligible,issues=inspect_page('<head>'+link('en','https://example.test/en')+link('EN','https://example.test/en')+'</head>')
        self.assertFalse(eligible);self.assertEqual(issues[0]['reason'],'duplicate_or_conflicting_language')
    def test_duplicate_attribute_is_reviewed(self):
        _,eligible,issues=inspect_page('<head><link rel="alternate" hreflang="en" hreflang="fr" href="https://example.test/en"></head>')
        self.assertFalse(eligible);self.assertEqual(issues[0]['reason'],'duplicate_attributes')
    def test_body_declaration_is_not_admitted(self):
        _,eligible,issues=inspect_page('<head></head><body>'+link('en','https://example.test/en')+'</body>')
        self.assertFalse(eligible);self.assertEqual(issues[0]['reason'],'alternate_outside_head')
    def test_body_closes_optional_head_end(self):
        _,eligible,issues=inspect_page('<head><title>Fixture</title><body>'+link('en','https://example.test/en'))
        self.assertFalse(eligible);self.assertTrue(issues)
    def test_optional_x_default_is_a_literal_code(self):
        _,eligible,_=inspect_page('<head>'+link('x-default','https://example.test/')+'</head>')
        self.assertEqual(eligible,{'x-default':'https://example.test/'})
    def test_fixture_missing_return_and_unknown_target_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)/'out';summary=run(ROOT/'fixtures/pages.json',ROOT/'group.json',out)
            report=json.loads((out/'report.json').read_text());states={r['state'] for r in report['relations']}
            self.assertTrue({'reciprocal','needs_review','missing_reciprocal'}<=states)
            unknown=[r for r in report['relations'] if r['target'].endswith('/es/guide')]
            self.assertTrue(all(r['state']=='needs_review' for r in unknown));self.assertEqual(summary['page_states']['needs_review'],1)
    def test_output_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)/'out';run(ROOT/'fixtures/pages.json',ROOT/'group.json',out)
            with self.assertRaises(FileExistsError):run(ROOT/'fixtures/pages.json',ROOT/'group.json',out)
    def test_group_rejects_duplicate_expected_language_codes(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'group.json';path.write_text(json.dumps({'pages':[{'url':'https://example.test/a','language':'en'},{'url':'https://example.test/b','language':'EN'}]}))
            with self.assertRaisesRegex(ValueError,'distinct'):load_group(path)
    def test_self_only_variants_do_not_pass_as_complete_group(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory);urls=['https://example.test/en','https://example.test/fr']
            for code,url in zip(['en','fr'],urls):(folder/(code+'.html')).write_text('<head>'+link(code,url)+'</head>')
            pages=[dict(url=url,path=code+'.html',format='html',captured_at='2026-12-25T00:00:00Z',status='completed',success=True,http_status=200,truncated=False) for code,url in zip(['en','fr'],urls)]
            (folder/'pages.json').write_text(json.dumps({'mode':'manual','pages':pages}))
            (folder/'group.json').write_text(json.dumps({'pages':[{'url':url,'language':code} for code,url in zip(['en','fr'],urls)]}))
            result=run(folder/'pages.json',folder/'group.json',folder/'out')
            self.assertEqual(result['declaration_issues'],2)

if __name__=='__main__':unittest.main()
