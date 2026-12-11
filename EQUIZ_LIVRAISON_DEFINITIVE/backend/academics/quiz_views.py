"""D1: validate real student configuration; no generation or attempt creation."""
from rest_framework import serializers
from rest_framework.response import Response
from accounts.permissions import IsStudentUser
from .models import Chapitre, Document
from .module_views import ModuleBase, visible_modules, missing
from .views import StrictInput
from .v42_gateway import configured
from .course_knowledge import read_knowledge, VERSION
from .course_status import attach_teacher_status
from .document_views import with_extraction_status
from .v42_contract import has_ready_knowledge
from .quiz_rules import difficulty_plan
from .reserve_simple import POLICY, GROUPS, canonical, module_groups
from .catalog import QUESTION_TYPES, module_orientations
from .models import FastQuestion, QuizAttempt
from django.db.models import F

# New attempts only; historical records and the scoring engine remain unchanged.
NEW_QUIZ_COUNTS = (5, 10, 15, 20)


class QuizConfiguration(StrictInput):
    response_format = serializers.ChoiceField(choices=("single",))
    module = serializers.UUIDField()
    chapters = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=100)
    documents = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=100)
    orientations = serializers.ListField(child=serializers.ChoiceField(choices=QUESTION_TYPES), required=False, allow_empty=True, max_length=8)
    difficulty = serializers.ChoiceField(choices=("easy", "medium", "hard"))
    count = serializers.ChoiceField(choices=NEW_QUIZ_COUNTS)
    language = serializers.ChoiceField(choices=("fr",), default="fr")

    def validate(self, attrs):
        # StrictInput requires every declared field, including optional ones.
        # Language and orientation may be omitted by legacy clients.
        # DRF has already validated all field values and applied the default.
        supplied = set(self.initial_data)
        allowed = set(self.fields)
        required = allowed - {"language", "orientations"}
        if not required.issubset(supplied) or not supplied.issubset(allowed):
            raise serializers.ValidationError("Unexpected or missing fields.")
        selected=attrs.get('orientations',[])
        if len(set(selected))!=len(selected) or len(selected)>attrs['count']:
            raise serializers.ValidationError({'orientations':'Duplicate or too many orientations.'})
        for field in ('chapters', 'documents'):
            if len(set(attrs[field])) != len(attrs[field]):
                raise serializers.ValidationError({field: 'Duplicate selection.'})
        return attrs


def available_documents(module):
    return Document.objects.filter(chapitre__module=module, chapitre__date_archivage__isnull=True,
                                   date_archivage__isnull=True)


def error(code, status=400):
    return Response({'code': code}, status=status)


class QuizOptionsView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ['get', 'head', 'options']

    def get(self, request, module_id):
        module = visible_modules(request.user).filter(pk=module_id).first()
        if module is None:
            return missing()
        chapters = list(Chapitre.objects.filter(module=module, date_archivage__isnull=True).order_by('date_creation', 'id').values('id', 'titre'))
        docs = list(with_extraction_status(available_documents(module)).order_by('date_creation', 'id').values('id', 'chapitre_id', 'nom', 'extraction', 'extraction_pending'))
        ready = read_knowledge([d['id'] for d in docs if d['extraction'] in ('PRET','PARTIEL')])
        # Reuse the existing status reader, but expose neither checkpoint nor page data.
        statuses = [{'id': str(d['id']), 'extraction': d['extraction']} for d in docs]
        attach_teacher_status(statuses)
        states = {d['id']: d['analysis']['state'] for d in statuses}
        by_chapter = {c['id']: [] for c in chapters}
        seen = {canonical(q['stem']) for questions in QuizAttempt.objects.filter(student=request.user,module=module).values_list('questions',flat=True).iterator(chunk_size=100) for q in questions}
        from collections import defaultdict
        stems = defaultdict(set)
        for did,key,stem in FastQuestion.objects.filter(document_id__in=[d['id'] for d in docs],fingerprint=F('document__empreinte'),policy=POLICY).values_list('document_id','record__group','record__row__stem').iterator(chunk_size=200):
            if key in GROUPS and isinstance(stem,str):stems[(str(did),key)].add(canonical(stem))
        for d in docs:
            if d['chapitre_id'] in by_chapter:
                doc_id = str(d['id'])
                admissible = d['extraction'] in ('PRET','PARTIEL') and has_ready_knowledge(ready.get(doc_id), VERSION)
                processing = d['extraction_pending'] or (d['extraction'] in ('PRET','PARTIEL') and states[doc_id] in ('PENDING', 'ANALYZING'))
                by_chapter[d['chapitre_id']].append({'id': doc_id, 'nom': d['nom'], 'extraction': d['extraction'],
                    'reserve': {k:{'available':len(stems[(doc_id,k)]),'unseen':len(stems[(doc_id,k)]-seen)} for k in module_groups(module)},
                    'analysis_ready': admissible, 'analysis_state': 'READY' if admissible else 'PROCESSING' if processing else 'UNAVAILABLE'})
        return Response({'module': str(module.pk), 'orientations':module_orientations(module),
                         'chapters': [{'id': str(c['id']), 'titre': c['titre'], 'documents': by_chapter[c['id']]} for c in chapters]})


class QuizValidateView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ['post', 'options']

    def post(self, request):
        serializer = QuizConfiguration(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return configuration_response(request.user, data)


def configuration_response(user, data):
    module = visible_modules(user).filter(pk=data['module']).first()
    if module is None:
        return missing()
    if not set(data.get('orientations',[]))<=set(module_orientations(module)):
        return error('ORIENTATION_NOT_ALLOWED')
    chapters = set(Chapitre.objects.filter(module=module, date_archivage__isnull=True, pk__in=data['chapters']).values_list('pk', flat=True))
    if chapters != set(data['chapters']):
        return missing()
    query = available_documents(module).filter(pk__in=data['documents'], chapitre_id__in=chapters)
    docs = list(query.values('id', 'chapitre_id', 'extraction'))
    if {d['id'] for d in docs} != set(data['documents']):
        return missing()
    if {d['chapitre_id'] for d in docs} != chapters:
        return error('CHAPTER_WITHOUT_DOCUMENT')
    for doc in query.values('extraction', 'pages').iterator(chunk_size=1):
        if doc['extraction'] not in ('PRET','PARTIEL') or not isinstance(doc['pages'], list) or not any(isinstance(p, str) and p.strip() for p in doc['pages']):
            return error('DOCUMENT_ANALYSIS_NOT_READY', 409)
    ready = read_knowledge([d['id'] for d in docs])
    if not all(has_ready_knowledge(ready.get(str(d['id'])), VERSION) for d in docs):
        return error('DOCUMENT_ANALYSIS_NOT_READY', 409)
    plan = difficulty_plan(data['difficulty'], data['count'])
    return Response({'validated': True, 'generation_available': configured(),
                     'count': data['count'], 'choices_per_question': 4,
                     'response_format': data['response_format'], 'difficulty_plan': plan,
                     'chapter_count': len(chapters), 'document_count': len(docs),
                     'partial_document_count': sum(d['extraction'] == 'PARTIEL' for d in docs)})
