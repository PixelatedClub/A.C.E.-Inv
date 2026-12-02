"""Learn local vocabulary from consistent, approved CIC examples."""
from collections import defaultdict
import json
import re

from .catalog_inventory import item_key
from .cic_matching import canonical, row_quantity


def approved_aliases(connection, profile, catalog):
    """Require two different cadets, compatible sizes, and no conflicting mapping.

    Only the original item answer is considered. Identity fields stay in the
    database and are never added to the searchable vocabulary.
    """
    evidence = defaultdict(lambda: defaultdict(set))
    labels = {}
    for card in connection.execute('''SELECT cc.card_id,cc.cadet_email,r.original_json
            FROM cic_cards cc JOIN cic_remote r USING(card_id) WHERE cc.status='Approved' '''):
        original = json.loads(card['original_json']).get('answers', {})
        groups = defaultdict(list)
        for line in connection.execute('SELECT * FROM cic_lines WHERE card_id=?', (card['card_id'],)):
            groups[line['group_key']].append(line)
        for group, lines in groups.items():
            targets = {item_key(line['item_no']) for line in lines}
            raw = str(original.get(profile['field_map'].get(group+'.sizes', ''), '') or '').strip()
            count = str(original.get(profile['field_map'].get(group+'.count', ''), '') or '').strip()
            if len(targets) != 1 or not raw or not count.isdigit() or sum(line['quantity'] for line in lines) != int(count):
                continue
            if any(separator in raw for separator in ('\n',';','|')) or len(raw) > 180:
                continue
            key = next(iter(targets))
            target = catalog.get(key)
            if target is None or target['group'] != group:
                continue
            phrase, quantity = row_quantity(raw)
            if quantity is not None and quantity != int(count):
                continue
            tokens = canonical(phrase)
            size = canonical(target['size'])
            size = [word for i, word in enumerate(size) if i == 0 or word != size[i-1]]
            if size and size not in (['onesize'], ['standard']) and not any(tokens[i:i+len(size)] == size for i in range(len(tokens))):
                continue
            # Missing garment variants must continue to produce alternatives.
            if group in ('ocp.coat','ocp.trousers') and not {'summer','allweather'} & set(tokens):
                continue
            if group in ('ptg.shirt','ptg.shorts') and not re.search(r'\bold\b|\bnew\b|cotton|dry[ -]?fit|general purpose|running', phrase, re.I):
                continue
            if group in ('ocp.boots','blues.shoes','blues.rank') and target.get('sex') in ('M','F'):
                if ('male' if target['sex']=='M' else 'female') not in tokens:
                    continue
            alias = (group, tuple(tokens))
            evidence[alias][key].add(card['cadet_email'].strip().casefold())
            labels[alias] = phrase
    result = defaultdict(list)
    for alias, targets in evidence.items():
        if len(targets) == 1:
            key, cadets = next(iter(targets.items()))
            if len(cadets) >= 2:
                result[key].append(labels[alias])
    return result
