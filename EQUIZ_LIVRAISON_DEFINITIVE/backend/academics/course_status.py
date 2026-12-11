"""Status of the extracted portion, never exposes course content."""
from .course_analyzer import VERSION
from .extraction_policy import TEXT_AVAILABLE


def document_status(extraction, state=None, saved=0, usable=False):
    if extraction != 'PRET' and not (extraction == 'PARTIEL' and usable):
        return {'state':'BLOCKED','saved_passages':0}
    if state not in ('ANALYZING','READY','FAILED'):
        return {'state':'PENDING','saved_passages':0}
    return {'state':state,'saved_passages':int(saved or 0)}


def attach_teacher_status(rows):
    from django.db import connection
    ids=[str(row['id']) for row in rows if row['extraction'] in ('PRET','PARTIEL')]
    found={}
    if ids and connection.vendor=='postgresql':
        with connection.cursor() as cur:
            cur.execute(f"""SELECT d.id,k.state,COALESCE(jsonb_array_length(k.checkpoint),0)
                FROM public.document_pedagogique d
                LEFT JOIN equiz_rag.course_knowledge k ON k.document_id=d.id
                    AND k.fingerprint=d.empreinte AND k.analyzer_version=%s
                WHERE d.id=ANY(%s::uuid[]) AND d.date_archivage IS NULL AND {TEXT_AVAILABLE}""",[VERSION,ids])
            found={str(did):(state,saved,True) for did,state,saved in cur.fetchall()}
    for row in rows:
        row['analysis']=document_status(row['extraction'],*found.get(str(row['id']),(None,0,False)))
