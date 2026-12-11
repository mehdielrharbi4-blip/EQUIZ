"""Pure quiz rules shared by configuration and future persistent attempts."""
COUNTS = (5, 10, 15, 20, 30)
DIFFICULTIES = ('easy', 'medium', 'hard', 'progressive')
CHOICES = ('A', 'B', 'C', 'D')


def difficulty_plan(difficulty, count):
    if difficulty not in DIFFICULTIES or type(count) is not int or count not in COUNTS:
        raise ValueError('Invalid difficulty or count')
    if difficulty != 'progressive':
        return [difficulty] * count
    q, r = divmod(count, 3)
    return ['easy'] * (q + (r > 0)) + ['medium'] * (q + (r > 1)) + ['hard'] * q


def validate_choice_set(values, response_format, *, key=False, option_count=4):
    if type(option_count) is not int or option_count not in (3, 4):
        raise ValueError("Invalid option count")
    if option_count == 3 and response_format != "single":
        raise ValueError("Three-choice quizzes require a single answer")
    if not isinstance(values, list) or any(type(v) is not str or v not in CHOICES[:option_count] for v in values):
        raise ValueError('Invalid choices')
    if len(set(values)) != len(values):
        raise ValueError('Repeated choice')
    limits = {'single': (1, 1), 'multiple': (2, 3)} if key else {'single': (0, 1), 'multiple': (0, 4)}
    if response_format not in limits:
        raise ValueError('Invalid format')
    lo, hi = limits[response_format]
    if not lo <= len(values) <= hi:
        raise ValueError('Invalid number of choices')
    return frozenset(values)


def score_question(correct, submitted, response_format, *, option_count=4):
    """Exact set match: no partial credit, unanswered = zero."""
    expected = validate_choice_set(correct, response_format, key=True, option_count=option_count)
    actual = validate_choice_set(submitted, response_format, option_count=option_count)
    return int(expected == actual)
