"""Bounded saved-observation contract for this independent repository."""
from datetime import datetime
import json
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES=2*1024*1024

def valid_url(value):
    if not isinstance(value,str) or any(ord(c)<32 for c in value):raise ValueError('URL must be text without control characters')
    parsed=urlsplit(value)
    if parsed.scheme not in {'http','https'} or not parsed.hostname or parsed.username is not None or parsed.password is not None or parsed.fragment:
        raise ValueError('Use HTTP(S) source URLs without credentials or fragments')
    return value

def accepted(row):
    code=row.get('http_status')
    return row.get('status')=='completed' and row.get('success') is True and type(code) is int and 200<=code<300 and row.get('truncated') is False

def dump(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def load(path,expected_format):
    path=Path(path).resolve()
    if path.stat().st_size>MAX_BYTES:raise ValueError('Manifest exceeds2MiB')
    data=json.loads(path.read_text(encoding='utf-8'));rows=data['pages']
    if data.get('mode') not in {'demo','capture','manual'}:raise ValueError('Unknown observation mode')
    if not isinstance(rows,list) or not 1<=len(rows)<=20:raise ValueError('Use1to20 explicit observations')
    result=[];seen=set()
    for number,row in enumerate(rows,1):
        url=valid_url(row['url'])
        if url in seen:raise ValueError('Source URLs must be distinct in one inventory')
        seen.add(url)
        captured=row['captured_at']
        if not isinstance(captured,str) or datetime.fromisoformat(captured.replace('Z','+00:00')).tzinfo is None:raise ValueError('captured_at needs an ISO timestamp with timezone')
        record={key:row.get(key) for key in ('url','captured_at','status','success','http_status','truncated','task_id')}
        record.update(observation=number,accepted=False)
        text=None
        if not accepted(row):record['reason']='unaccepted_observation'
        elif row.get('format')!=expected_format or not isinstance(row.get('path'),str):record['reason']='missing_or_wrong_format'
        else:
            target=(path.parent/row['path']).resolve();target.relative_to(path.parent)
            try:
                if target.stat().st_size>MAX_BYTES:record['reason']='content_too_large'
                else:
                    with target.open(encoding='utf-8',newline='') as stream:text=stream.read()
                    if not text.strip():record['reason']='empty_content';text=None
                    else:record['accepted']=True
            except UnicodeDecodeError:record['reason']='invalid_utf8'
            except OSError:record['reason']='unreadable_content'
        result.append((record,text))
    return data['mode'],result
