"""Level-based recommendations, with nearby-level and repetition fallbacks."""
import random
from ..assessment.questions import LEVEL_ORDER, LEVEL_INDEX
from .topics import TOPICS, topic_tags


def card_topics(card):
    return topic_tags(' '.join(str(card.get(k) or '') for k in ('title','module_theme','plain_definition')))


def select_cards(cards, count=3, level='', theme='', exclude_ids=(), learned_ids=(), weak_themes=()):
    pool = [c for c in cards if not theme or c.get('module_theme') == theme or (theme in TOPICS and theme in card_topics(c))]
    excluded = set(exclude_ids)
    learned = set(learned_ids)
    random.shuffle(pool)
    index = LEVEL_INDEX.get(level)
    def rank(card):
        d = LEVEL_INDEX.get(card.get('difficulty'), 0)
        return (card['id'] in learned, card['id'] in excluded,
                not bool(set(card_topics(card)) & set(weak_themes)) if weak_themes else False,
                abs(d - index) if index is not None else 0,
                d > index if index is not None else False)
    pool.sort(key=rank)
    return pool[:count]
