#!/usr/bin/env python3
"""Synchronize public Telegram posts and editorial tags; keep a last-good archive."""
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,os,time
from blog_source import ROOT,read_archive,save_archive,fetch_page,cache_photos,MAX_PAGES
from blog_tags import assign_tags

def sync(backfill=False,retag=False,offline_tags=False):
    records,state=read_archive();known=set(records);pages=[];all_seen=set();incoming={};before=None
    complete=state.get('archive_complete',False)
    missing_photos=any(not (ROOT/'site'/im['path']).exists() for r in records.values() for im in r['source'].get('images',[]))
    full=backfill or not complete or not records or missing_photos
    for page_no in range(MAX_PAGES):
        try:messages,seen=fetch_page(before)
        except ValueError:
            if full and pages and before is not None and before<=25:
                complete=True;break
            raise
        print(f'Public archive page {page_no+1}: {min(seen)}..{max(seen)} ({len(messages)} messages)',flush=True)
        pages.append((messages,seen));all_seen.update(seen);incoming.update(messages)
        oldest=min(seen)
        if oldest<=1:
            complete=True;break
        if not full and page_no>=1 and known.intersection(messages):break
        if before is not None and oldest>=before:raise RuntimeError('Pagination did not advance')
        before=oldest;time.sleep(.35)
    else:
        if full:raise RuntimeError('Archive backfill exceeded its safe limit; retaining the previous archive')
    if not incoming:raise RuntimeError('Empty public feed; retaining the previous archive')
    # Revisit one historic window each hour, so old edits/deletions are not ignored.
    if records and not full:
        identifiers=sorted(known,reverse=True)
        windows=[identifiers[i:i+20] for i in range(0,len(identifiers),20)]
        selected=windows[(int(datetime.now(timezone.utc).timestamp())//3600)%len(windows)]
        historic_before=max(selected)+1
        if not any(min(m)<=min(selected) and max(m)>=max(selected) for m,_ in pages):
            try:
                messages,seen=fetch_page(historic_before);pages.append((messages,seen));incoming.update(messages);all_seen.update(seen)
            except Exception as exc:print(f'::warning::Historic window postponed: {type(exc).__name__}')
    missing=state.get('missing',{})
    for ident in known:
        covered=any(seen and min(seen)<=ident<=max(seen) for _,seen in pages)
        key=str(ident)
        if ident in all_seen:missing.pop(key,None)
        elif covered:
            missing[key]=missing.get(key,0)+1
            if missing[key]>=2:records.pop(ident,None);missing.pop(key,None)
    for ident,source in incoming.items():
        old=records.get(ident,{})
        source=cache_photos(source,old.get('source'))
        records[ident]={'source':source,'editorial':old.get('editorial',{})}
    count,method=assign_tags(records,force=retag or missing_photos,offline=offline_tags)
    state={'schema':1,'channel':'tsarev_startup','archive_complete':complete,
           'checked_date':datetime.now(timezone.utc).date().isoformat(),'missing':missing}
    save_archive(records,state)
    report={'posts':len(records),'new':len(set(incoming)-known),'classified':count,'tagging':method,'pages':len(pages),'complete':complete}
    print(json.dumps(report,ensure_ascii=False))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--backfill',action='store_true');p.add_argument('--retag',action='store_true');p.add_argument('--offline-tags',action='store_true')
    a=p.parse_args();sync(a.backfill,a.retag,a.offline_tags)
