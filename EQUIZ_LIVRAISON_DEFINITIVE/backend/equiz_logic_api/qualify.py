"""Synthetic pedagogical qualification. Nothing here automatically approves a model.
Run one or several small cases, review author drafts and judge explanation manually.
"""
import argparse, json, sys, time
from adaptive import MODELS, Pool, AdaptiveJournal, allowed_provider
from simple import author, audit, check_draft, Invalid, Rejected
from api_transport import APIError

# source, question, correct, two distractors. All invented, non-confidential.
CASES={
 'fr':{
 'concepts':('La dérivée d’une fonction constante est nulle en tout point.','Quelle est la dérivée d’une fonction constante ?','0','1','La constante elle-même'),
 'calcul':('La vitesse moyenne est v=d/t, avec d en m et t en s. Pour d=120 m et t=10 s, v=12 m/s.','Quelle est la vitesse moyenne pour 120 m en 10 s ?','12 m/s','1200 m/s','0,0833 m/s'),
 'analyse':('Si la force est constante, doubler la masse divise l’accélération par deux selon a=F/m.','À force constante, que devient l’accélération quand la masse double ?','Elle est divisée par deux.','Elle double.','Elle reste constante.'),
 'application':('Un filtre passe-bas atténue les fréquences élevées et transmet les fréquences basses.','Quel filtre convient pour atténuer le bruit haute fréquence ?','Un filtre passe-bas','Un filtre passe-haut','Un filtre passe-bande centré sur le bruit'),
 'algo':('En Python, range(3) produit 0, 1 et 2. La somme de ces valeurs vaut 3.','Quel est le résultat de sum(range(3)) en Python ?','3','6','2'),
 'grammaire':('Au présent de l’indicatif, le verbe finir à la première personne du singulier est « je finis ».','Quelle est la forme correcte au présent ?','Je finis.','Je finit.','Je finissent.'),
 'vocabulaire':('Un synonyme de rapide est véloce ; lent est son antonyme.','Quel mot est synonyme de rapide ?','Véloce','Lent','Immobile'),
 'comprehension':('Le laboratoire ouvre à huit heures et ferme à dix-sept heures. Il reste fermé le dimanche.','Quel jour le laboratoire reste-t-il fermé ?','Dimanche','Lundi','Vendredi')},
 'en':{
 'concepts':('The derivative of a constant function is zero everywhere.','What is the derivative of a constant function?','0','1','The constant itself'),
 'calcul':('Average speed is v=d/t, with d in m and t in s. For 120 m in 10 s, v=12 m/s.','What is the average speed for 120 m in 10 s?','12 m/s','1200 m/s','0.0833 m/s'),
 'analyse':('At constant force, doubling mass halves acceleration according to a=F/m.','At constant force, what happens to acceleration when mass doubles?','It halves.','It doubles.','It stays constant.'),
 'application':('A low-pass filter attenuates high frequencies and passes low frequencies.','Which filter attenuates high-frequency noise?','A low-pass filter','A high-pass filter','A band-pass filter centered on the noise'),
 'algo':('In Python, range(3) yields 0, 1 and 2. Their sum is 3.','What is the result of sum(range(3)) in Python?','3','6','2'),
 'grammaire':('In the simple present, the third-person singular form of walk is walks.','Which simple present sentence is correct?','She walks.','She walk.','She walking.'),
 'vocabulaire':('Swift means fast; slow is an antonym of fast.','Which word is a synonym of fast?','Swift','Slow','Motionless'),
 'comprehension':('The laboratory opens at eight and closes at seventeen. It is closed on Sundays.','On which day is the laboratory closed?','Sunday','Monday','Friday')},
 'ar':{
 'concepts':('مشتقة الدالة الثابتة تساوي الصفر في كل نقطة.','ما مشتقة الدالة الثابتة؟','0','1','الثابت نفسه'),
 'calcul':('السرعة المتوسطة تساوي المسافة مقسومة على الزمن. عند قطع 120 مترا في 10 ثوان تكون السرعة 12 مترا في الثانية.','ما السرعة المتوسطة عند قطع 120 مترا في 10 ثوان؟','12 متر/ثانية','1200 متر/ثانية','0.0833 متر/ثانية'),
 'analyse':('عند ثبات القوة، تؤدي مضاعفة الكتلة إلى انخفاض التسارع إلى النصف وفق العلاقة a=F/m.','ماذا يحدث للتسارع عند مضاعفة الكتلة مع ثبات القوة؟','ينخفض إلى النصف','يتضاعف','يبقى ثابتا'),
 'application':('يمرر مرشح الترددات المنخفضة الترددات المنخفضة ويضعف الترددات العالية.','أي مرشح يصلح لإضعاف الضوضاء عالية التردد؟','مرشح الترددات المنخفضة','مرشح الترددات العالية','مرشح نطاق متمركز حول تردد الضوضاء'),
 'algo':('في بايثون تعطي range(3) القيم 0 و1 و2 ومجموعها 3.','ما ناتج sum(range(3)) في بايثون؟','3','6','2'),
 'grammaire':('جمع المؤنث السالم لكلمة معلمة هو معلمات.','ما جمع المؤنث السالم لكلمة معلمة؟','معلمات','معلمون','معلمتين'),
 'vocabulaire':('كلمة سريع مرادفة لكلمة عاجل في سياق سرعة الإنجاز، وضدها بطيء.','ما مرادف سريع في سياق سرعة الإنجاز؟','عاجل','بطيء','ساكن'),
 'comprehension':('يفتح المختبر في الساعة الثامنة ويغلق في الساعة السابعة عشرة. ويظل مغلقا يوم الأحد.','في أي يوم يظل المختبر مغلقا؟','الأحد','الاثنين','الجمعة')}
}
class Single:
    def __init__(self,pool,model,role):self.pool=pool;self.model=model;self.role=role
    def ask(self,task,instruction,payload,fields,temp):
        if self.pool.calls>=self.pool.max_calls:raise APIError(503,'API_BUDGET_EXHAUSTED')
        self.pool.calls+=1
        return self.pool.call(self.model,self.role,task,instruction,payload,fields,temp)

def qualify(alias,role,orientation,lang):
    model=MODELS[alias]
    if not allowed_provider(model):return {'model':alias,'role':role,'orientation':orientation,'lang':lang,'status':'SKIPPED_FREE_ACCOUNT_OR_KEY'}
    src,question,right,d1,d2=CASES[lang][orientation]
    item={'texte_source':src,'course_context':src,'context_mode':'excerpt_only','notion':'','key':'synthetic::1','doc_id':'synthetic','item_id':'1','page':1,'chapitre_id':'synthetic'}
    c={'id':1,'item':item,'orientation':orientation,'language':lang,'repair':0}
    journal=AdaptiveJournal();pool=Pool(journal,time.monotonic()+90,max_calls=3)
    w=Single(pool,model,role);t=time.monotonic();result={'model':alias,'role':role,'orientation':orientation,'lang':lang,'source':src}
    try:
        if role=='author':
            author(c,lang,w,journal);check_draft(c);result['draft']=c['draft'];result['status']='CHECKS_OK_REVIEW_REQUIRED'
        else:
            c['draft']={'question':question,'contexte':src if orientation=='comprehension' else '', 'bonne_reponse':right,'d1':d1,'d2':d2,'execution_kind':'none','execution':'NA'}
            r=audit(c,lang,w,journal,seed=1);result['question']=question;result['choices']=r['propositions'];result['answer']=r['bonne_reponse'];result['explanation']=r['explication'];result['status']='KEY_OK_REVIEW_REQUIRED'
    except APIError as e:result.update(status='API_ERROR',http=e.status,reason=e.reason)
    except (Rejected,Invalid,ValueError) as e:result.update(status='REJECTED',reason=str(e)[:500])
    except Exception as e:result.update(status='LOCAL_ERROR',reason=type(e).__name__)
    finally:pool.close()
    result.update(seconds=round(time.monotonic()-t,2),metrics=journal.summary());return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',nargs='+',choices=MODELS,required=True);p.add_argument('--role',choices=['author','judge','both'],default='both');p.add_argument('--orientation',choices=['all',*CASES['fr']],default='concepts');p.add_argument('--language',choices=['all','fr','en','ar'],default='fr');a=p.parse_args()
    # One small invocation per case. Do not run all combinations without checking quota.
    blocked=set()
    for alias in a.model:
        if MODELS[alias].provider in blocked:continue
        cases=[(lang,orientation,role) for lang in (CASES if a.language=='all' else [a.language]) for orientation in (CASES[lang] if a.orientation=='all' else [a.orientation]) for role in (['author','judge'] if a.role=='both' else [a.role])]
        for lang,orientation,role in cases:
            r=qualify(alias,role,orientation,lang);print(json.dumps(r,ensure_ascii=False),flush=True)
            if r['status']=='API_ERROR':
                if r.get('http') in (401,402,403,429):blocked.add(MODELS[alias].provider)
                break
