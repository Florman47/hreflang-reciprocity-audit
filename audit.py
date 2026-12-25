#!/usr/bin/env python3
"""Inspect literal HTML language-alternate declarations within a supplied page group."""
import argparse
from collections import Counter,defaultdict
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from sources import dump,load,valid_url

CODE=re.compile(r'(?:[a-z]{2,3}(?:-[a-z0-9]{2,8})*|x-default)\Z',re.I)


class Alternates(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.head=False;self.rows=[]
    def handle_starttag(self,tag,attrs):
        if tag=='head':self.head=True
        if tag=='body':self.head=False
        if tag!='link':return
        values=dict(attrs)
        if 'alternate' not in (values.get('rel') or '').lower().split() or 'hreflang' not in values:return
        self.rows.append({'line':self.getpos()[0],'language':values.get('hreflang'),'href':values.get('href'),'in_head':self.head,
            'duplicate_attributes':any(sum(key==name for key,value in attrs)>1 for name in ('rel','hreflang','href'))})
    def handle_endtag(self,tag):
        if tag=='head':self.head=False


def load_group(path):
    group=json.loads(Path(path).read_text(encoding='utf-8'));rows=group['pages']
    if not isinstance(rows,list) or not 1<=len(rows)<=20:raise ValueError('Use1to20 expected variants')
    seen=set();codes=set()
    for row in rows:
        valid_url(row['url'])
        if row['url'] in seen:raise ValueError('Group URLs must be distinct')
        seen.add(row['url'])
        if not isinstance(row.get('language'),str) or not CODE.fullmatch(row['language']):raise ValueError('Expected language must use the supported literal tag shape')
        row['language']=row['language'].lower()
        if row['language']=='x-default':raise ValueError('x-default is an optional alternate declaration, not an expected source language')
        if row['language'] in codes:raise ValueError('Expected language codes must be distinct within this variant group')
        codes.add(row['language'])
    return rows


def inspect_page(html):
    parser=Alternates();parser.feed(html);parser.close();issues=[];by_code=defaultdict(list)
    for row in parser.rows:
        if row['duplicate_attributes']:issues.append({'reason':'duplicate_attributes','line':row['line']});continue
        code=row['language']
        if not row['in_head']:issues.append({'reason':'alternate_outside_head','line':row['line']});continue
        if not isinstance(code,str) or not CODE.fullmatch(code):issues.append({'reason':'unsupported_language_shape','line':row['line']});continue
        href=row['href']
        try:valid_url(href)
        except (ValueError,TypeError):issues.append({'reason':'non_absolute_or_unsupported_href','line':row['line']});continue
        by_code[code.lower()].append(href)
    eligible={}
    for code,targets in by_code.items():
        if len(targets)!=1:issues.append({'reason':'duplicate_or_conflicting_language','language':code,'targets':targets})
        else:eligible[code]=targets[0]
    return parser.rows,eligible,issues


def run(manifest,group_path,out):
    mode,observations=load(manifest,'html');group=load_group(group_path);expected={row['url']:row['language'] for row in group}
    observed={source['url']:(source,html) for source,html in observations};pages={}
    for url,language in expected.items():
        source,html=observed.get(url,({'url':url},None))
        if html is None:pages[url]=dict(source,expected_language=language,page_state='needs_review',reason='unobserved_or_unaccepted_source',declarations=[],eligible={},issues=[]);continue
        declarations,eligible,issues=inspect_page(html)
        if eligible.get(language)!=url:issues.append({'reason':'missing_or_ambiguous_self_reference','language':language})
        for target,target_language in expected.items():
            if target!=url and eligible.get(target_language)!=target:
                issues.append({'reason':'missing_or_ambiguous_expected_variant','language':target_language,'target':target})
        pages[url]=dict(source,expected_language=language,page_state='checked',declarations=declarations,eligible=eligible,issues=issues)
    relations=[]
    for url,page in pages.items():
        if page['page_state']!='checked':continue
        for language,target in page['eligible'].items():
            state='reciprocal';reason=None
            if target not in pages:state='needs_review';reason='target_outside_group'
            elif pages[target]['page_state']!='checked':state='needs_review';reason='target_unobserved_or_unaccepted'
            elif language!='x-default' and expected[target]!=language:state='needs_review';reason='language_target_disagrees_with_group'
            elif pages[target]['eligible'].get(expected[url])!=url:state='missing_reciprocal';reason='return_pair_not_uniquely_observed'
            relations.append({'source':url,'language':language,'target':target,'state':state,'reason':reason})
    summary=dict(mode=mode,pages=len(pages),page_states=dict(Counter(p['page_state'] for p in pages.values())),
        declaration_issues=sum(len(p['issues']) for p in pages.values()),relations=dict(Counter(r['state'] for r in relations)))
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    dump(out/'report.json',dict(summary=summary,pages=list(pages.values()),relations=relations,
        extra_source_urls=[url for url in observed if url not in expected],
        scope='Literal HTML head declarations within supplied group. Tag shape only; no registry validation, language detection, HTTP-Link/sitemap comparison, indexing or ranking guarantee.'))
    ids={url:index for index,url in enumerate(expected,1)}
    lines=['# Hreflang relationship review','',f'Mode: `{mode}`. Group pages: {len(pages)}. Declaration review items: {summary["declaration_issues"]}.','',
           '| Source page | Language | Target page | State |','|---|---|---|---|']
    lines += [f"| {ids[r['source']]} | {r['language']} | {ids.get(r['target'],'outside group')} | {r['state']} |" for r in relations]
    lines+=['','Page numbers follow the group file. report.json retains exact source URLs, literal declarations and review reasons. A missing observation is not proof of a missing return declaration.']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    for name in ('demo','audit'):
        p=sub.add_parser(name);p.add_argument('--out',type=Path,required=True)
        if name=='audit':p.add_argument('--manifest',type=Path,required=True);p.add_argument('--group',type=Path,required=True)
    args=parser.parse_args();root=Path(__file__).parent
    try:summary=run(root/'fixtures/pages.json' if args.command=='demo' else args.manifest,root/'group.json' if args.command=='demo' else args.group,args.out)
    except (OSError,ValueError,KeyError,TypeError) as error:parser.exit(1,str(error)+'\n')
    print(json.dumps(summary));print('Report: '+str(args.out/'report.md'))
    review=summary['declaration_issues'] or summary['page_states'].get('needs_review') or any(k!='reciprocal' for k in summary['relations'])
    return 0 if args.command=='demo' else (2 if review else 0)
if __name__=='__main__':raise SystemExit(main())
