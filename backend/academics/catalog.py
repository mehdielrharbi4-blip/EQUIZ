"""Validated E-QUIZ catalog. Orientations are independent from response formats.
The original V8 prototype remains unchanged. No claim of quiz engine readiness.
"""

ORIENTATION_ROWS = (
    ('knowledge', '📘', 'Connaissances et concepts', 'Knowledge and concepts', 'المعارف والمفاهيم'),
    ('calculation', '🧮', 'Calcul et résolution', 'Calculation and problem-solving', 'الحساب وحل المسائل'),
    ('analysis', '🧠', 'Analyse et raisonnement', 'Analysis and reasoning', 'التحليل والاستدلال'),
    ('application', '💡', 'Application et interprétation', 'Application and interpretation', 'التطبيق والتفسير'),
    ('code', '💻', 'Algorithmique et programmation', 'Algorithms and programming', 'الخوارزميات والبرمجة'),
    ('grammar', '✍️', 'Grammaire et syntaxe', 'Grammar and syntax', 'القواعد والتركيب'),
    ('vocabulary', '🔤', 'Vocabulaire et traduction', 'Vocabulary and translation', 'المفردات والترجمة'),
    ('reading_comprehension', '📖', 'Compréhension de texte', 'Reading comprehension', 'فهم النصوص'),
)

MODULE_ICON_ROWS = (
    ('📐', 'Mathématiques', 'Mathematics', 'الرياضيات'),
    ('⚛️', 'Physique', 'Physics', 'الفيزياء'),
    ('⚙️', 'Mécanique', 'Mechanics', 'الميكانيكا'),
    ('🌡️', 'Thermodynamique', 'Thermodynamics', 'الديناميكا الحرارية'),
    ('🫁', 'Biomédical', 'Biomedical engineering', 'الهندسة الطبية الحيوية'),
    ('💻', 'Informatique', 'Computer science', 'المعلوميات'),
    ('🧪', 'Chimie', 'Chemistry', 'الكيمياء'),
    ('⚡', 'Électronique', 'Electronics', 'الإلكترونيات'),
    ('📊', 'Statistiques', 'Statistics', 'الإحصاء'),
    ('🇫🇷', 'Français', 'French', 'الفرنسية'),
    ('🇬🇧', 'Anglais', 'English', 'الإنجليزية'),
    ('🇪🇸', 'Espagnol', 'Spanish', 'الإسبانية'),
    ('🇨🇳', 'Mandarin', 'Mandarin Chinese', 'الصينية المندرينية'),
    ('📖', 'Littérature', 'Literature', 'الأدب'),
    ('📚', 'Général / Autre', 'General / Other', 'عام / أخرى'),
)

RESPONSE_FORMAT_ROWS = (
    ('single', '◉', 'Réponse unique', 'Single answer', 'إجابة واحدة', 1, 1),
)

QUESTION_TYPES = tuple(row[0] for row in ORIENTATION_ROWS)
def module_orientations(module):
    explicit = getattr(module, 'types_autorises', None)
    if isinstance(explicit, list):
        valid = [o for o in QUESTION_TYPES if o in explicit]
        if valid: return valid
    icon = getattr(module, 'icone', '')
    if icon in ('🇫🇷','🇬🇧','🇪🇸','🇨🇳'):
        return ['grammar','vocabulary','reading_comprehension']
    if icon == '📖': return ['knowledge','analysis','reading_comprehension']
    if icon == '💻': return ['knowledge','calculation','analysis','application','code']
    if icon == '📚': return ['knowledge','analysis','application','reading_comprehension']
    return ['knowledge','calculation','analysis','application']

MODULE_ICONS = tuple(row[0] for row in MODULE_ICON_ROWS)
RESPONSE_FORMATS = tuple(row[0] for row in RESPONSE_FORMAT_ROWS)
CHOICES_PER_QUESTION = 4


def labels(fr, en, ar):
    return {"FR": fr, "EN": en, "AR": ar}


def catalog_data():
    """One catalog for all clients; no module, student or document data."""
    return {
        "version": 2,
        "orientations": [
            {"id": key, "icon": icon, "labels": labels(fr, en, ar)}
            for key, icon, fr, en, ar in ORIENTATION_ROWS
        ],
        "module_icons": [
            {"icon": icon, "labels": labels(fr, en, ar)}
            for icon, fr, en, ar in MODULE_ICON_ROWS
        ],
        "response_formats": [
            {"id": key, "icon": icon, "labels": labels(fr, en, ar),
             "min_correct": minimum, "max_correct": maximum}
            for key, icon, fr, en, ar, minimum, maximum in RESPONSE_FORMAT_ROWS
        ],
        "choices_per_question": CHOICES_PER_QUESTION,
    }
