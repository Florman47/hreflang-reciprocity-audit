#!/usr/bin/env python3
"""Read a small explicit URL list through the installed SDK, preserving page outcomes."""
import argparse
from datetime import datetime,timezone
import os
from pathlib import Path
from sources import accepted,dump,valid_url,MAX_BYTES

REQUEST_FORMAT = 'rawData'

def capture(urls,out,client):
    from nstdata_ai_crawl import ScrapeRequestDto,NstDataApiError
    if not 1<=len(urls)<=20 or len(set(urls))!=len(urls):raise ValueError('Use1to20 distinct URLs')
    for url in urls:valid_url(url)
    out=Path(out);out.mkdir(parents=True,exist_ok=False);(out/'pages').mkdir()
    records=[];dump(out/'pages.json',{'mode':'capture','pages':records,'iteration_finished':False})
    for index,url in enumerate(urls,1):
        row=dict(url=url,captured_at=datetime.now(timezone.utc).isoformat(),status='error',success=False,http_status=None,truncated=None,
                 format='markdown' if REQUEST_FORMAT=='markdown' else 'html',request_format=REQUEST_FORMAT)
        try:
            result=client.submit_scrape_task_sync(ScrapeRequestDto(url=url,formats=[REQUEST_FORMAT],onlyMainContent=False,timeout=60000))
            row.update(status=result.status,success=result.success,task_id=result.id)
            if result.data is not None:
                data=result.data;row.update(http_status=data.metadata.statusCode if data.metadata else None,truncated=data.truncated)
                if accepted(row):
                    if REQUEST_FORMAT=='rawData':
                        raw=data.get_raw_data();body=raw.decode('utf-8') if raw is not None else None
                    elif REQUEST_FORMAT=='markdown':body=data.get_markdown()
                    else:body=data.get_html()
                    if isinstance(body,str) and body.strip() and len(body.encode('utf-8'))<=MAX_BYTES:
                        relative=f"pages/{index:03d}."+('md' if REQUEST_FORMAT=='markdown' else 'html')
                        with (out/relative).open('w',encoding='utf-8',newline='') as stream:stream.write(body)
                        row['path']=relative
                    else:row['error_kind']='missing_empty_or_large_content'
        except NstDataApiError as error:row['error_kind']=error.kind
        except UnicodeError:row['error_kind']='invalid_utf8'
        records.append(row);dump(out/'pages.json',{'mode':'capture','pages':records,'iteration_finished':False})
    dump(out/'pages.json',{'mode':'capture','pages':records,'iteration_finished':True})
    return records

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--urls',type=Path,required=True);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    token=os.environ.get('NSTDATA_API_TOKEN')
    if not token:parser.exit(1,'Set NSTDATA_API_TOKEN in the environment.\n')
    from nstdata_ai_crawl import NstDataClient
    urls=[s.strip() for s in args.urls.read_text().splitlines() if s.strip() and not s.lstrip().startswith('#')]
    try:
        with NstDataClient(token,max_response_bytes=4*1024*1024) as client:rows=capture(urls,args.out,client)
    except (OSError,ValueError,TypeError) as error:parser.exit(1,str(error)+'\n')
    print('Saved '+str(len(rows))+' page outcomes to '+str(args.out/'pages.json'))
    return 0 if all(row.get('path') for row in rows) else 2
if __name__=='__main__':raise SystemExit(main())
