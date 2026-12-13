"""Small paired GSM8K test-split pilot; Python standard library only."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import platform
import random
import re
import time
import urllib.request

from check_setup import ROOT, render_prompt, save

DATA_URL = 'https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl'
INSTRUCTION = '\n\nSolve the problem. End your response with a line in the form #### number, containing only the final numeric answer after ####.'
NUMBER = re.compile(r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?')


def extract_answer(text):
    """Strict final-line extraction; never guess from intermediate numbers."""
    lines = text.strip().splitlines()
    if not lines or not lines[-1].strip().startswith('####'):
        return None
    value = lines[-1].strip()[4:].strip()
    if not NUMBER.fullmatch(value):
        return None
    return format(Decimal(value.replace(',', '')), 'f')


def load_questions(data, limit, seed):
    rows = []
    for index, line in enumerate(data.decode('utf-8').splitlines()):
        row = json.loads(line)
        if not isinstance(row.get('question'), str) or not row['question'].strip():
            raise ValueError(f'Invalid question at row {index}')
        answer = row.get('answer')
        if not isinstance(answer, str) or extract_answer(answer) is None:
            raise ValueError(f'Invalid reference answer at row {index}')
        rows.append(dict(id=f'test:{index}', question=row['question'],
                         reference_answer=answer, reference_numeric=extract_answer(answer)))
    if not 1 <= limit <= len(rows):
        raise ValueError(f'limit must be between 1 and {len(rows)}')
    return [rows[i] for i in sorted(random.Random(seed).sample(range(len(rows)), limit))]


def api(base, endpoint, payload=None, timeout=600):
    req = urllib.request.Request(base.rstrip('/') + endpoint,
          data=None if payload is None else json.dumps(payload).encode('utf-8'),
          headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def make_request(question, model, options):
    return {'model': model, 'prompt': render_prompt(question + INSTRUCTION),
            'raw': True, 'stream': False, 'keep_alive': 0, 'options': dict(options)}


def score_response(response, reference, budget):
    if not isinstance(response, dict):
        raise ValueError('API response is not an object')
    if response.get('error'):
        raise ValueError(str(response['error']))
    if response.get('done') is not True or not isinstance(response.get('response'), str):
        raise ValueError('Incomplete or malformed generation response')
    extracted = extract_answer(response['response'])
    reason = response.get('done_reason')
    truncated = reason == 'length'
    # Missing/unknown stop reasons at the budget are flagged separately.
    possible = not truncated and reason != 'stop' and response.get('eval_count', 0) >= budget
    match = extracted is not None and Decimal(extracted) == Decimal(reference)
    return {'extracted_answer': extracted, 'answer_matches_reference': match,
            'correct': bool(match and not truncated and not possible),
            'parse_failure': extracted is None, 'truncated': truncated,
            'possible_truncation': possible, 'done_reason': reason,
            'status': 'truncated' if truncated else 'possible_truncation' if possible
                      else 'parse_failure' if extracted is None else 'ok',
            **{key: response.get(key) for key in (
                'total_duration', 'load_duration', 'prompt_eval_duration',
                'eval_duration', 'prompt_eval_count', 'eval_count')}}


def summarize(records, models, expected):
    summary = {}
    for label in models:
        rows = [r for r in records if r['label'] == label]
        summary[label] = {
            'expected': expected, 'attempted': len(rows),
            'correct': sum(r['correct'] for r in rows),
            'accuracy_all_attempts': sum(r['correct'] for r in rows) / len(rows) if rows else None,
            'errors': sum(r['status'] == 'error' for r in rows),
            'parse_failures': sum(r.get('parse_failure', False) for r in rows),
            'truncations': sum(r.get('truncated', False) for r in rows),
            'possible_truncations': sum(r.get('possible_truncation', False) for r in rows),
            'wall_seconds': sum(r['wall_seconds'] for r in rows)}
    return summary


def run_pairs(questions, config, out, base, timeout, call=api):
    records = []
    labels = list(config['models'])
    for index, question in enumerate(questions):
        # Alternate which model runs first, while preserving matched requests.
        for label in labels if index % 2 == 0 else labels[::-1]:
            model = config['models'][label]
            body = make_request(question['question'], model, config['options'])
            prefix = f'{index:03d}-{label}'
            save(out / f'{prefix}-request.json', body)
            record = {'question_id': question['id'], 'label': label, 'model': model,
                      'reference_numeric': question['reference_numeric'], 'correct': False,
                      'started_at': datetime.now(timezone.utc).isoformat()}
            start = time.perf_counter()
            try:
                response = call(base, '/api/generate', body, timeout=timeout)
                save(out / f'{prefix}-response.json', response)
                record.update(score_response(response, question['reference_numeric'], config['options']['num_predict']))
            except (OSError, ValueError, TypeError) as exc:
                record.update(status='error', error_type=type(exc).__name__, error=str(exc))
            record['wall_seconds'] = time.perf_counter() - start
            save(out / f'{prefix}-result.json', record)
            records.append(record)
            with (out / 'results.jsonl').open('a', encoding='utf-8') as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + '\n')
            save(out / 'summary.json', summarize(records, config['models'], len(questions)))
            print(f"{question['id']} {label}: {record['status']}, correct={record['correct']}, {record['wall_seconds']:.1f}s", flush=True)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=3)
    parser.add_argument('--sample-seed', type=int, default=42)
    parser.add_argument('--num-predict', type=int, default=512)
    parser.add_argument('--dataset', type=Path, help='Local official test.jsonl; otherwise download it')
    parser.add_argument('--url', default='http://localhost:11434')
    parser.add_argument('--timeout', type=float, default=600)
    parser.add_argument('--dry-run', action='store_true', help='Save selected data and paired requests without inference')
    args = parser.parse_args()
    if args.limit < 1 or args.num_predict < 1 or args.timeout <= 0:
        parser.error('limit, num-predict, and timeout must be positive')
    config = json.loads((ROOT / 'config/pilot.json').read_text(encoding='utf-8'))
    config['options']['num_predict'] = args.num_predict
    if set(config['models']) != {'original', 'abliterated'}:
        parser.error('config must contain original and abliterated models')
    out = ROOT / 'runs' / datetime.now(timezone.utc).strftime('gsm8k_%m-%d-%Y_%H-%M-%S_%f_UTC')
    out.mkdir(parents=True)
    print(f'Records: {out}', flush=True)
    save(out / 'config.json', config)
    save(out / 'environment.json', {'python': platform.python_version(), 'platform': platform.platform(),
         'server_url': args.url, 'timeout_seconds': args.timeout,
         'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         'prompt_helper_sha256': hashlib.sha256((ROOT/'scripts/check_setup.py').read_bytes()).hexdigest()})
    started = time.perf_counter()
    try:
        if args.dataset:
            data = args.dataset.read_bytes()
        else:
            with urllib.request.urlopen(DATA_URL, timeout=args.timeout) as response:
                data = response.read()
        questions = load_questions(data, args.limit, args.sample_seed)
        (out / 'dataset.jsonl').write_bytes(data)
        save(out / 'dataset_manifest.json', {'source': str(args.dataset.resolve()) if args.dataset else DATA_URL,
             'sha256': hashlib.sha256(data).hexdigest(), 'split': 'test', 'sample_seed': args.sample_seed,
             'selected_ids': [q['id'] for q in questions], 'selection': 'seeded sample without replacement, sorted by source row'})
        save(out / 'questions.json', questions)
        if args.dry_run:
            for index, question in enumerate(questions):
                for label, model in config['models'].items():
                    save(out / f'{index:03d}-{label}-request.json', make_request(question['question'], model, config['options']))
        else:
            # Preserve metadata errors but still record each attempted generation.
            for filename, endpoint, payload in [('server_version', '/api/version', None),
                    ('installed_models', '/api/tags', None)] + [
                    (label+'-show', '/api/show', {'model': model}) for label, model in config['models'].items()]:
                try:
                    save(out / f'{filename}.json', api(args.url, endpoint, payload, timeout=args.timeout))
                except (OSError, ValueError) as exc:
                    save(out / f'{filename}-error.json', {'error': str(exc)})
            records = run_pairs(questions, config, out, args.url, args.timeout)
            print(json.dumps(summarize(records, config['models'], len(questions)), indent=2))
        save(out / 'run_status.json', {'status': 'dry_run' if args.dry_run else 'completed',
             'wall_seconds': time.perf_counter() - started})
    except (OSError, ValueError, KeyboardInterrupt) as exc:
        save(out / 'run_status.json', {'status': 'interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed',
             'error': str(exc), 'wall_seconds': time.perf_counter() - started})
        raise SystemExit(f'Pilot stopped: {exc}; records: {out}') from exc


if __name__ == '__main__':
    main()
