"""Level-based recommendations, with nearby-level and repetition fallbacks."""
import random
from ..assessment.questions import LEVEL_ORDER, LEVEL_INDEX


def select_cards(cards, count=3, level='', theme='', exclude_ids=(), learned_ids=()):
    pool = [c for c in cards if not theme or c.get('module_theme') == theme]
    excluded = set(exclude_ids)
    learned = set(learned_ids)
    random.shuffle(pool)
    index = LEVEL_INDEX.get(level)
    def rank(card):
        d = LEVEL_INDEX.get(card.get('difficulty'), 0)
        return (card['id'] in learned, card['id'] in excluded,
                abs(d - index) if index is not None else 0,
                d > index if index is not None else False)
    pool.sort(key=rank)
    return pool[:count]
