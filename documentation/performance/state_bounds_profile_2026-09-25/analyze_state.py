"""Attribute unmerged native leaf samples to reviewed ARM64 instruction ranges."""
import collections
import json
import re
import sys
from pathlib import Path

from parse_sample import parse_sample

ROOT = Path(__file__).resolve().parent
ENTRY = 0x37a74
# Half-open ranges from the unchanged 9bb6074a native image. No source-line costs.
REGIONS = [
    ('countdown', 0x37b34, 0x37b44),
    ('receive_and_processed_updates', 0x37b44, 0x37b58),
    ('loop_advance', 0x37b58, 0x37b64),
    ('trade_validation', 0x37b64, 0x37bb4),
    ('sequence_and_counter_validation', 0x37bb4, 0x37bcc),
    ('instrument_bounds_and_flags', 0x37bcc, 0x37bec),
    ('event_time_and_feed_age', 0x37bec, 0x37c0c),
    ('receive_time_ordering', 0x37c0c, 0x37c1c),
    ('book_price_and_size_validation', 0x37c1c, 0x37c44),
    ('instrument_address_mark_and_pending', 0x37c44, 0x37c54),
    ('pending_queue_matching_and_fill_call', 0x37c54, 0x37cd8),
    ('rebalance', 0x37cd8, 0x37d24),
    ('queue_arrival', 0x37d24, 0x37d68),
    ('rebalance', 0x37d68, 0x37fd4),
    ('queue_arrival', 0x37fd4, 0x37ff0),
    ('queue_arrival', 0x37b28, 0x37b34),
]


def analyze(path):
    result = parse_sample(path)
    image = re.findall(r'^\s*(0x[0-9a-f]+) -\s+(0x[0-9a-f]+) \+_factor_cache[^\n]+', path.read_text(), re.M)
    assert len(image) == 1
    base, limit = map(lambda v: int(v, 16), image[0])
    symbols = []
    for line in (ROOT / 'native-symbols.txt').read_text().splitlines():
        match = re.match(r'^([0-9a-f]+) [tT] (.+)', line)
        if match:
            symbols.append((int(match[1], 16), match[2]))
    methods = [(start, symbols[i + 1][0], symbol) for i, (start, symbol) in enumerate(symbols[:-1])
               if symbol.startswith('(anonymous namespace)::TopOfBookBacktester::')]
    result['native_frames'] = []
    for node in result.pop('all_nodes'):
        exclusive = node['inclusive'] - node['children']
        if not exclusive or 'com.apple.main-thread' not in node['thread']:
            continue
        bracket = re.search(r'\[(0x[0-9a-f]+)([^\]]*)\]', node['frame'])
        if bracket and base <= int(bracket[1], 16) <= limit and bracket[2]:
            raise ValueError('Native addresses were merged: capture cannot support instruction attribution')
        addresses = re.findall(r'\[(0x[0-9a-f]+)\]', node['frame'])
        if len(addresses) != 1:
            continue
        absolute = int(addresses[0], 16)
        if not base <= absolute <= limit:
            continue
        pc = absolute - base
        matches = [(start, symbol) for start, end, symbol in methods if start <= pc < end]
        assert len(matches) <= 1
        if matches:
            start, symbol = matches[0]
            result['native_frames'].append(dict(frame=f'{symbol} + {pc-start} [{hex(absolute)}]',
                                                exclusive=exclusive, raw_frame=node['frame']))
    result['native_exclusive_samples'] = sum(f['exclusive'] for f in result['native_frames'])
    assert result['native_exclusive_samples'] > 0
    result['native_fraction_of_main_thread_observations'] = result['native_exclusive_samples'] / result['main_thread_samples']
    result.pop('native_source_line_exclusive_samples')
    result.pop('native_symbol_exclusive_samples')
    result['native_image_base'] = hex(base)
    result['symbolized_method_ranges'] = [dict(start=hex(start), end_exclusive=hex(end), symbol=symbol)
                                          for start, end, symbol in methods]
    counts = collections.Counter()
    pcs = collections.Counter()
    for frame in result['native_frames']:
        if not frame['exclusive']:
            continue
        text = frame['frame']
        # Refuse source-grouped multiple offsets rather than distributing counts.
        match = re.search(r'\+ (\d+)\s+\[0x[0-9a-f]+\]', text)
        if not match:
            raise ValueError(f'not an unmerged instruction frame: {text}')
        offset = int(match[1])
        if '::process_queue_batch(' in text:
            pc = ENTRY + offset
            matches = [name for name, start, end in REGIONS if start <= pc < end]
            assert len(matches) <= 1
            region = matches[0] if matches else 'batch_entry_exit_or_exception'
            pcs[(pc, region)] += frame['exclusive']
        elif '::fill(' in text:
            region = 'fill_accounting'
        else:
            region = 'other_native_methods'
        counts[region] += frame['exclusive']
    assert sum(counts.values()) == result['native_exclusive_samples']
    assembly = {}
    for line in (ROOT / 'native-loop-disassembly.txt').read_text().splitlines():
        match = re.match(r'\s*([0-9a-f]+):\s+(?:[0-9a-f]{2} ){3}[0-9a-f]{2}\s+(.+)', line)
        if match:
            assembly[int(match[1], 16)] = match[2]
    assert all(pc in assembly for pc, _ in pcs)
    result.pop('warning')
    result['regions'] = {name: dict(samples=count, native_percent=100 * count / sum(counts.values()))
                         for name, count in counts.most_common()}
    result['instructions'] = [dict(address=hex(pc), offset=pc - ENTRY, region=region, samples=count,
                                   instruction=assembly[pc]) for (pc, region), count in pcs.most_common()]
    result['limitation'] = 'Exclusive sampled IP shares; no cycle, branch-miss, causality, or speedup attribution.'
    return result


if __name__ == '__main__':
    captures = sys.argv[1:] or ['sparse-permitted', 'dense-raw']
    result = dict(diagnostic_only=True, source_and_binary_unchanged=True,
                  regions=[dict(name=name, start=hex(start), end_exclusive=hex(end))
                           for name, start, end in REGIONS],
                  captures={name: analyze(ROOT / name / 'sample.txt') for name in captures})
    (ROOT / 'analysis.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    for name, capture in result['captures'].items():
        print(name, capture['native_exclusive_samples'], json.dumps(capture['regions'], indent=2))
        print(json.dumps(capture['instructions'][:12], indent=2))
