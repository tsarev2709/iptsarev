"""Free local semantic tagging, with cached decisions and a lexical fallback.

Editorial tags never alter source messages and never require channel hashtags.
"""
from pathlib import Path
import hashlib,json,os,re
from blog_source import ROOT,text_fingerprint

CONFIG=json.loads((ROOT/'content/blog-topics.json').read_text(encoding='utf8'))
TOPICS={t['id']:t for t in CONFIG['topics']}
VERSION='semantic-v3-'+hashlib.sha256(json.dumps(CONFIG,sort_keys=True).encode()).hexdigest()[:10]
CURATION_PATH=ROOT/'content/blog-curation.json'
CURATION=json.loads(CURATION_PATH.read_text(encoding='utf8')) if CURATION_PATH.exists() else {}

def keyword_scores(text,title=''):
    alltext=text.casefold();title=title.casefold();scores={}
    for ident,topic in TOPICS.items():
        hits=0
        for word in topic['keywords']:
            pattern=r'(?<!\w)'+re.escape(word) if len(word)<=3 else re.escape(word)
            hits+=min(3,len(re.findall(pattern,alltext)))
            if re.search(pattern,title):hits+=3
        scores[ident]=min(hits/12,1)
    return scores

def choose(scores,lexical,semantic=True):
    order=sorted(scores,key=lambda k:scores[k],reverse=True)
    if not order:return ['notes']
    best=order[0]
    if best=='notes' or (semantic and scores[best]<.24 and max(lexical.values(),default=0)<.2):return ['notes']
    if not semantic and scores[best]==0:return ['notes']
    result=[best]
    for key in order[1:]:
        if key=='notes':continue
        if semantic:
            accept=scores[key]>=.37 and scores[key]>=scores[best]-.075 and lexical.get(key,0)>=.16
        else:accept=scores[key]>=.4 and scores[key]>=scores[best]-.2
        if accept:result.append(key)
        if len(result)==2:break
    return result

def assign_tags(records,force=False,offline=False):
    pending=[]
    for r in records.values():
        editorial=r.get('editorial',{})
        fingerprint=text_fingerprint(r['source'])
        review=CURATION.get(str(r['source']['id']),{})
        needs_review=review.get('text_fingerprint')==fingerprint and editorial.get('tags')!=review.get('tags')
        if force or needs_review or editorial.get('version')!=VERSION or editorial.get('text_fingerprint')!=fingerprint or (editorial.get('method')=='local-keyword-fallback' and not offline):
            pending.append(r)
    if not pending:return 0,'cached'
    semantic=None
    if not offline:
        try:
            import numpy as np
            from fastembed import TextEmbedding
            model=TextEmbedding(model_name=CONFIG['model'],cache_dir=os.environ.get('BLOG_MODEL_CACHE',str(ROOT/'.cache/blog-model')),threads=2)
            descriptions=[];owners=[]
            for topic in CONFIG['topics']:
                for desc in topic['descriptions']:descriptions.append(desc);owners.append(topic['id'])
            prototypes=np.array(list(model.embed(descriptions,batch_size=16)))
            prototypes=prototypes/np.maximum(np.linalg.norm(prototypes,axis=1,keepdims=True),1e-9)
            texts=[];slices=[]
            for r in pending:
                text=r['source']['text'];title=text.split('\n',1)[0]
                chunks=[title+'\n'+text[:650]]
                if len(text)>1000:chunks.append(text[len(text)//2:len(text)//2+700])
                if len(text)>2000:chunks.append(text[-700:])
                slices.append((len(texts),len(chunks)));texts.extend(chunks)
            vectors=np.array(list(model.embed(texts,batch_size=12)))
            vectors=vectors/np.maximum(np.linalg.norm(vectors,axis=1,keepdims=True),1e-9)
            semantic=[]
            for offset,count in slices:
                matrix=vectors[offset:offset+count]@prototypes.T
                per_topic={}
                for ident in TOPICS:
                    cols=[i for i,key in enumerate(owners) if key==ident]
                    # The opening/title gives the topic; other chunks disambiguate it.
                    per_topic[ident]=float(.7*matrix[0,cols].max()+.3*matrix[:,cols].max())
                semantic.append(per_topic)
        except Exception as exc:
            print(f'::warning::Semantic tagging unavailable ({type(exc).__name__}); using the free fallback and keeping the site current')
    for i,r in enumerate(pending):
        source=r['source'];title=source['text'].split('\n',1)[0]
        lexical=keyword_scores(source['text'],title)
        scores={key:val+.06*lexical[key] for key,val in semantic[i].items()} if semantic is not None else lexical
        tags=choose(scores,lexical,semantic is not None)
        anchors={
            'ai':r'chatgpt|чатгпт|claude|клод|нейрон|нейросет|вайбкод|(?<!\w)ии(?!\w)|(?<!\w)ai(?!\w)',
            'brand':r'личн\w*\s+бренд|блог|рилс|контент',
            'sales':r'продаж|маркет|клиент|лидген|лпр|воронк',
            'product':r'mvp|прототип|продукт|(?<!\w)сайт|разработ',
            'team':r'ваканси|ищем|ищет|сооснов|команд|ответственн|партн[её]р',
            'focus':r'вниман|энерги|продуктив|прокраст|устал|игнорир|рефлекси|оптимизм|ученик',
            'creative':r'альбом|музык|спектакл|творчеств|театр|поздрав',
            'business':r'стартап|предприним|бизнес-модел|пивот'
        }
        explicit=[key for key,pattern in anchors.items() if re.search(pattern,title.casefold())]
        explicit.sort(key=lambda key:scores[key],reverse=True)
        if explicit:tags=list(dict.fromkeys(explicit+[t for t in tags if t!='notes']))[:2]
        elif len(source['text'])<180:tags=['notes']
        method=CONFIG['model'] if semantic is not None else 'local-keyword-fallback'
        review=CURATION.get(str(source['id']),{})
        if review.get('text_fingerprint')==text_fingerprint(source):tags=review['tags'];method='editorial-review'
        r['editorial']={'tags':tags,'method':method,
            'version':VERSION,'text_fingerprint':text_fingerprint(source),
            'scores':{key:round(scores[key],3) for key in sorted(scores,key=scores.get,reverse=True)[:3]}}
    return len(pending),'semantic' if semantic is not None else 'fallback'
