"""V3.1 pedagogical guidance; methods only, no bank of questions.
Sources: Shute (2008), doi:10.3102/0034654307313795;
Feng et al. (2024), https://aclanthology.org/2024.findings-naacl.193/;
Fernandez et al. (2024), https://aclanthology.org/2024.emnlp-main.512/;
https://www.epfl.ch/education/teaching/teaching-guide-2/grading-and-marking/examination-types-and-advice/multiple-choice-tests/;
https://www.cmu.edu/teaching/assessment/assesslearning/creatingexams.html
Additional sources for V3.2: ERRANT (Bryant et al. 2017), https://aclanthology.org/P17-1074/;
https://github.com/chrisjbryant/errant ; MQM, https://www.themqm.org/mqm-pillars/typology/;
Force Concept Inventory, https://doi.org/10.1103/PhysRevPhysEducRes.14.010106;
chemical equilibrium errors, https://pubs.rsc.org/en/content/articlelanding/2002/rp/b0rp90030c/unauth;
reading comprehension, https://doi.org/10.1016/j.learninstruc.2020.101396;
historical reasoning, https://doi.org/10.1007/s10648-007-9056-1;
novice programming, https://eric.ed.gov/?id=EJ1110361.
The mappings below are E-QUIZ design choices inspired by these sources, not validated empirical taxonomies.
"""
import re, unicodedata

EXPLANATION = {
 'concepts':'Recall the relevant definition or necessary property in one or two short sentences.',
 'calcul':'State the applicable course relation and the result; no step-by-step derivation.',
 'analyse':'State the key implication or reason for the conclusion.',
 'application':'Identify the course rule that makes the answer appropriate in this case.',
 'algo':'Name the decisive instruction, condition or execution behavior, without a full trace unless necessary.',
 'grammaire':'Recall the grammatical rule that makes the answer correct.',
 'vocabulaire':'Give the contextual meaning or translation and a brief cue if useful.',
 'comprehension':'Identify the relevant information or inference in the displayed passage.'}
# These are generation hints, not acceptance rules. No source-specific questions or answers.
ORIENTATION_ERRORS = {'concepts': ('neighboring concept substitution',
              'definition reversal',
              'negation',
              'missing essential property',
              'extra unjustified property',
              'necessary vs sufficient condition',
              'confuse category and instance',
              'part vs whole',
              'process vs result',
              'quantity vs its measurement',
              'exception treated as definition'),
 'calcul': ('numerator/denominator inversion',
            'wrong sign',
            'wrong arithmetic operation',
            'missing coefficient',
            'wrong exponent or root',
            'wrong order of operations',
            'wrong unit or scale conversion',
            'percent vs fraction',
            'wrong rounding or significant figures',
            'wrong variable substitution',
            'wrong formula under the givens',
            'omit a term',
            'wrong initial or boundary value',
            'absolute vs relative change'),
 'analyse': ('reverse implication',
             'confuse correlation and causation',
             'swap cause and effect',
             'omit a hypothesis',
             'generalize a special case',
             'confuse necessary and sufficient conditions',
             'wrong comparison baseline',
             'wrong quantifier',
             'confuse local and global result',
             'extrapolate beyond evidence',
             'confuse possibility with necessity',
             'misread counterexample'),
 'application': ('apply a neighboring rule',
                 'use the right rule outside its conditions',
                 'choose the wrong parameter',
                 'omit a procedural step',
                 'reverse step order',
                 'confuse objective and means',
                 'use wrong reference or baseline',
                 'transfer a rule to an incompatible context',
                 'ignore a limiting condition'),
 'algo': ('off-by-one',
          'wrong index',
          'wrong loop bound',
          'wrong Boolean operator',
          'wrong comparison',
          'wrong branch',
          'wrong initialization',
          'wrong accumulator update',
          'wrong scope',
          'wrong type or conversion',
          'wrong mutation or aliasing',
          'wrong recursion base case',
          'wrong return value',
          'wrong execution order'),
 'grammaire': ('agreement',
               'number',
               'gender',
               'person',
               'tense',
               'aspect',
               'mood',
               'irregular inflection',
               'article or determiner',
               'preposition',
               'pronoun or reference',
               'auxiliary',
               'word order',
               'missing or extra grammatical element',
               'spelling or accent',
               'punctuation when assessed',
               'negation placement',
               'case or grammatical function'),
 'vocabulaire': ('false friend',
                 'contextually wrong sense',
                 'near synonym with different meaning',
                 'antonym',
                 'wrong register only if tested',
                 'wrong collocation',
                 'wrong word family',
                 'wrong part of speech',
                 'literal mistranslation',
                 'omitted meaning',
                 'added meaning',
                 'overly broad or narrow meaning',
                 'wrong technical term',
                 'confuse source and target language'),
 'comprehension': ('near-miss detail',
                   'wrong character or agent',
                   'wrong time or place',
                   'reverse chronology',
                   'main idea vs detail',
                   'literal vs figurative meaning',
                   'wrong pronoun referent',
                   'wrong cause or consequence',
                   'negated claim',
                   'unsupported inference when question asks what follows',
                   'overgeneralization',
                   'confuse narrator and author',
                   'misattribute a statement',
                   'confuse fact and opinion')}
GENERAL = 'Use a relevant learner error: inversion, omission, substitution, negation, wrong operation, wrong unit, overgeneralization, wrong procedure, wrong condition or interpretation. A simple distractor is fine if false, reasonably plausible and distinct. Never force a pattern or demand two different mechanisms. Accept correct paraphrases and equivalent results; never use them as distractors.'
DISCIPLINES = {'math': 'Wrong sign, reciprocal, exponent/root, coefficient, operation, domain of definition, missing '
         'hypothesis, quantifier, converse, derivative vs primitive, local vs global, equality vs '
         'approximation.',
 'physics': 'Swap numerator/denominator, wrong unit or sign, confuse related quantities or '
            'proportionalities, omit a condition, confuse vector and magnitude, reference frame, equilibrium '
            'vs motion, conservation vs constancy, force vs energy.',
 'thermo': 'Confuse isochoric/isobaric/isothermal/adiabatic, heat/work, state/path quantities, sign '
           'convention, system vs surroundings, intensive/extensive, equilibrium vs steady state, reversible '
           'vs irreversible.',
 'biomed': 'Confuse adjacent structures or mechanisms, flow direction, driving force, physical quantity or '
           'physiological role, pressure vs flow, diffusion vs convection, concentration vs amount, '
           'anatomical location, regulation vs response.',
 'mechanics': 'Confuse stress/strain, scalar/vector/tensor, indices, boundary conditions, material laws or '
              'reference frames, normal vs shear, displacement vs deformation, local vs resultant, '
              'constitutive vs equilibrium relation.',
 'chemistry': 'Wrong stoichiometric coefficient, charge, reagent/product, equilibrium direction, '
              'concentration or unit, mole vs mass, limiting reagent, reaction quotient vs equilibrium '
              'constant, oxidation vs reduction, kinetic vs thermodynamic control.',
 'computing': 'Off-by-one, wrong index, operator, branch, loop bound, type, returned value or scope, '
              'mutation vs copy, assignment vs comparison, base case, data structure, complexity, '
              'short-circuit, exception.',
 'robotics': 'Wrong frame, axis, sign, transform order, joint type or sensor/actuator role, position vs '
             'orientation, forward vs inverse kinematics, degrees vs radians, open vs closed loop.',
 'electronics': 'Confuse series/parallel, current/voltage, component function, polarity or formula, '
                'resistance/conductance, power/energy, peak/RMS, AC/DC, open/short circuit, input/output.',
 'economics': 'Confuse stock/flow, revenue/cost/profit, supply/demand, marginal/average, reverse a '
              'relationship, nominal/real, movement along vs shift of curve, elasticity vs slope, omit '
              'ceteris paribus.',
 'management': 'Confuse adjacent objectives, roles, methods, strategic/operational concepts or procedure '
               'stages, efficiency/effectiveness, indicator/goal, delegation/authority, risk/issue, '
               'resources/results.',
 'statistics': 'Confuse mean/median, variance/SD, conditional probability, population/sample, or omit '
               'assumptions, independence vs disjointness, correlation/causation, parameter/statistic, '
               'p-value/probability of hypothesis, confidence/prediction interval.',
 'languages': 'Use agreement, number, gender, tense, aspect, mood, irregular inflection, auxiliary, article, '
              'preposition, pronoun, word order, spelling, accent, false friend, collocation or contextual '
              'meaning error; only if relevant to assessed skill.',
 'literature': 'Confuse narrator/author, character roles, narrative viewpoint, chronology, theme/detail, '
               'literal/figurative sense, metaphor/comparison, tone, register, genre, textual evidence vs '
               'interpretation.',
 'history': 'Confuse chronology, actors, location, cause/consequence, context, primary/secondary source, '
            'claim/evidence, source perspective, continuity/change, contemporaneous vs later interpretation, '
            'anachronism.',
 'geography': 'Confuse scale, location, direction, map legend, spatial distribution, absolute/relative '
              'indicators, climate/weather, migration/urbanization, physical/human process.',
 'philosophy': 'Confuse thesis/argument, premise/conclusion, necessary/sufficient, validity/truth, '
               'example/counterexample, descriptive/normative, concept/instance, author position vs '
               'objection.',
 'law': 'Confuse rule/exception, jurisdiction, legal condition, duty/right, procedure/substance, fact/legal '
        'qualification, necessary/sufficient element, authority/date of rule; only use the course context.',
 'biology': 'Confuse structure/function, genotype/phenotype, transcription/translation, mitosis/meiosis, '
            'individual/population, cellular compartment, regulation/response, cause/consequence.',
 'accounting': 'Confuse assets/liabilities, debit/credit, revenue/cash receipt, cost/expense, accrual/cash, '
               'balance/flow, gross/net, accounting period, classification or sign.',
 'materials': 'Confuse elastic/plastic, strength/stiffness, stress/strain, microstructure/property, '
              'phase/composition, hardness/toughness, process conditions, unit or scale.'}
ALIASES = {'math': ('math', 'maths', 'mathematiques', 'mathematics', 'algebre', 'analyse mathematique', 'رياضيات'),
 'physics': ('physique', 'physics', 'optique', 'فيزياء'),
 'thermo': ('thermodynamique', 'thermo', 'thermodynamics', 'ديناميكا حرارية'),
 'biomed': ('biomed', 'biomedical', 'biomedecine', 'genie biomedical', 'physiologie'),
 'mechanics': ('mmc', 'mecanique des milieux continus', 'mechanics', 'mecanique', 'continuum mechanics'),
 'chemistry': ('chimie', 'chemistry', 'كيمياء'),
 'computing': ('informatique',
               'algorithmique',
               'computer science',
               'programming',
               'programmation',
               'info',
               'علوم الحاسوب'),
 'robotics': ('robotique', 'robotics'),
 'electronics': ('electronique', 'electronics', 'electricite'),
 'economics': ('economie', 'economics', 'اقتصاد'),
 'management': ('management', 'gestion'),
 'statistics': ('statistiques', 'statistics', 'probabilites', 'إحصاء'),
 'languages': ('langues',
               'languages',
               'francais',
               'anglais',
               'arabe',
               'espagnol',
               'french',
               'english',
               'arabic',
               'spanish',
               'linguistique',
               'linguistics',
               'اللغة العربية',
               'لغة',
               'idiomas'),
 'literature': ('litterature', 'literature', 'lettres', 'analyse litteraire', 'poesie', 'adab', 'أدب'),
 'history': ('histoire', 'history', 'historical studies', 'تاريخ'),
 'geography': ('geographie', 'geography', 'جغرافيا'),
 'philosophy': ('philosophie', 'philosophy', 'logique', 'فلسفة'),
 'law': ('droit', 'law', 'legal studies', 'قانون'),
 'biology': ('biologie', 'biology', 'genetique', 'cell biology', 'علم الأحياء'),
 'accounting': ('comptabilite', 'accounting', 'finance comptable', 'محاسبة'),
 'materials': ('materiaux', 'materials science', 'science des materiaux', 'metallurgie')}

def normalized(s):
 return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c)).strip()

def subject_guidance(item,orientation):
 # Optional subject metadata. No extra inference call, no compulsory classification.
 raw=next((item[k] for k in ('matiere','subject','discipline') if isinstance(item.get(k),str) and item[k].strip()),'')
 name=normalized(raw)
 domain=next((k for k,aliases in ALIASES.items() if name in tuple(normalized(a) for a in aliases)),None)
 if domain is None and name:
  hits=[(len(a),k) for k,aliases in ALIASES.items() for a in aliases if len(a)>=4 and re.search(r'(?<!\w)'+re.escape(normalized(a))+r'(?!\w)',name)]
  if hits:domain=max(hits)[1]
 if orientation in ('grammaire','vocabulaire'):domain='languages'
 if orientation=='algo':domain='computing'
 if domain:return DISCIPLINES[domain]
 # A compact fallback avoids putting the entire expanded catalogue in every prompt.
 compact=' | '.join(k+': '+v.split(',')[0] for k,v in DISCIPLINES.items())
 return 'Infer the relevant domain from the source and question; select only applicable hints. '+compact

def orientation_guidance(orientation):
 return '; '.join(ORIENTATION_ERRORS[orientation])

def brief_numeric(proof,answer,lang):
 return {'fr':f'Relation du cours : {proof["formula"]}. Résultat : {answer}.', 'en':f'Course relation: {proof["formula"]}. Result: {answer}.', 'ar':f'علاقة الدرس: {proof["formula"]}. النتيجة: {answer}.'}[lang]

def explanation_problem(d):
 # Reject only clear generation-process commentary, not short definitions or course paraphrases.
 e=normalized(d.get('explication',''))
 if re.fullmatch(r'(?:cela|ceci|cette reponse) (?:definit|reformule|reprend|paraphrase).{0,180}(?:sans utiliser la formulation originale|sans repeter le texte original)[.!]?',e):return 'explanation describes wording rather than the concept; give the actual course reason'
 if re.fullmatch(r'(?:this|the answer) (?:directly )?(?:defines|paraphrases|restates|rephrases).{0,180}(?:without (?:using|repeating) the original wording)[.!]?',e):return 'explanation describes wording rather than the concept; give the actual course reason'
 return None
