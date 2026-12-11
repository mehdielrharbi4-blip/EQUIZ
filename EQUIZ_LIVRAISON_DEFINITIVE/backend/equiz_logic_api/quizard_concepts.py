"""Concept allocation adapted from Quizard Generator 0.1.0 (MIT).
Original: Timothy Chia Kai Lun, generators/questions.py, _distribute_questions.
The allocation body is retained; plain Python records replace LlamaIndex nodes.
See QUIZARD_LICENSE.txt in this directory.
"""
import logging
from collections import defaultdict, Counter
from types import SimpleNamespace
from contract3 import canonical

logger = logging.getLogger(__name__)

def distribute_questions(num_questions, concept_groups, priority_topics=None):
    """
    Distribute questions across concepts with guaranteed minimums.

    Strategy:
    1. Guarantee at least 1 question for concepts matching priority topics
    2. Calculate weight for each concept (node_count * avg_score)
    3. Guarantee 1 question for remaining top concepts (up to num_questions)
    4. Distribute remaining questions proportionally by weight

    Args:
        num_questions: Total questions to generate
        concept_groups: Map of concept -> nodes
        priority_topics: Topics from instruction to prioritise (e.g., ["GCD", "LCM"])

    Returns:
        Map of concept -> question count
    """
    if type(num_questions) is not int or num_questions < 1:
        raise ValueError("positive question count required")
    if not concept_groups:
        return {}

    # calculate weights for each concept
    concept_weights = {}
    for concept, nodes in concept_groups.items():
        node_count = len(nodes)
        avg_score = sum(n.score for n in nodes) / node_count if node_count > 0 else 0
        # weight = node count * (1 + average relevance score)
        concept_weights[concept] = node_count * (1 + avg_score)

    # identify priority concepts (concepts that match any priority topic)
    priority_concepts = set()
    if priority_topics:
        priority_topics_lower = [t.lower() for t in priority_topics]
        for concept in concept_groups.keys():
            concept_lower = concept.lower()
            if any(topic in concept_lower for topic in priority_topics_lower):
                priority_concepts.add(concept)

        if priority_concepts:
            logger.info(f"Priority concepts matching extracted topics: {priority_concepts}")

    # sort concepts by priority first, then weight
    def concept_sort_key(item):
        concept, weight = item
        # priority concepts get boosted weight
        is_priority = concept in priority_concepts
        return (is_priority, weight)

    sorted_concepts = sorted(concept_weights.items(), key=concept_sort_key, reverse=True)

    distribution = {}

    # Phase 1: Guarantee 1 question for top concepts (priority first)
    guaranteed_count = min(num_questions, len(sorted_concepts))
    for i in range(guaranteed_count):
        concept = sorted_concepts[i][0]
        distribution[concept] = 1

    remaining = num_questions - guaranteed_count

    # Phase 2: Distribute remaining questions proportionally
    if remaining > 0:
        # only consider concepts that already have allocation
        allocated_concepts = [(c, w) for c, w in sorted_concepts[:guaranteed_count]]
        total_weight = sum(w for _, w in allocated_concepts)

        for concept, weight in allocated_concepts:
            proportion = weight / total_weight if total_weight > 0 else 0
            additional = int(remaining * proportion)
            distribution[concept] += additional

    # Phase 3: Distribute any leftover questions to top concepts
    allocated_total = sum(distribution.values())
    if allocated_total < num_questions:
        deficit = num_questions - allocated_total
        for i in range(deficit):
            concept = sorted_concepts[i % guaranteed_count][0]
            distribution[concept] += 1

    # set 0 for concepts not in distribution
    for concept in concept_groups.keys():
        if concept not in distribution:
            distribution[concept] = 0

    return distribution

def concept_key(item):
    title = item.get("notion")
    return canonical(title) if isinstance(title, str) and title.strip() else item["key"]

class ConceptPlanner:
    """Soft concept allocation within each required orientation.
    Rejections may move production to other eligible sources. No new model call.
    """
    def __init__(self, pools, quota):
        self.groups = {}
        self.targets = {}
        self.attempts = Counter()
        self.global_usage = Counter()
        for orientation, count in quota.items():
            groups = defaultdict(list)
            for item in pools[orientation]:
                groups[concept_key(item)].append(item)
            self.groups[orientation] = groups
            # No relevance vector exists in Groq's verified snapshot.
            # Use score=0: the upstream weight reduces to evidence count.
            nodes = {key: [SimpleNamespace(score=0.0) for _ in items]
                     for key, items in groups.items()}
            self.targets[orientation] = distribute_questions(count, nodes)

    def pick(self, orientation, attempted, used, source_priority):
        groups = self.groups[orientation]
        target = self.targets[orientation]
        key = min(groups, key=lambda k: (
            self.attempts[orientation, k] / max(1, target[k]),
            self.global_usage[k], -target[k]))
        item = min(groups[key], key=lambda i: (
            attempted[orientation, i["key"]], used[i["key"]], source_priority(i)))
        self.attempts[orientation, key] += 1
        self.global_usage[key] += 1
        return item
