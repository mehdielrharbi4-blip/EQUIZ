"""Dedicated FreeLLMAPI direct worker: there is no Groq quiz fallback."""
import json,os,sys
from api_transport import APIError

def validate_context(body):
    if set(body) not in ({'kb','selected','language','seed'},{'kb','selected','language','seed','history'}):
        raise ValueError('invalid request keys')
    kb = body['kb']
    for doc in kb['documents']:
        pages = doc.get('page_contexts')
        if not isinstance(pages,dict):
            raise ValueError('missing page context')
        for item in doc['items']:
            text = item['texte_source']
            page = pages.get(str(item['page']))
            if not isinstance(page,str) or not isinstance(text,str) or not text.strip() or text not in page:
                raise ValueError('invalid source context')


def run_api(body):
    validate_context(body)
    if os.environ.get('EQUIZ_QUIZ_TRANSPORT')!='freellmapi':raise APIError(503,'API_TRANSPORT_NOT_CONFIGURED')
    from combined_engine import execute
    return execute(body)

if __name__=='__main__':
    try:
        if os.environ.get('EQUIZ_LOGIC_API_ALLOW_COURSE')!='1':raise APIError(403,'COURSE_PERMISSION_REQUIRED')
        result=run_api(json.load(sys.stdin))
    except APIError as exc:
        result={'error':'UNAVAILABLE','reason':exc.reason}
    except Exception as exc:
        print('LOGIC_API_EXCEPTION '+type(exc).__name__,file=sys.stderr,flush=True)
        result={'error':'INVALID_OUTPUT','reason':'LOCAL_EXCEPTION'}
    print(json.dumps(result,ensure_ascii=False))
