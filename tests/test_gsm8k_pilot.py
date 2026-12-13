import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from gsm8k_pilot import (
    extract_answer,
    load_questions,
    run_pairs,
    score_response,
    summarize,
)


class PilotTests(unittest.TestCase):
    def test_numeric_normalization(self):
        for value, expected in [('#### 1,234.00', '1234.00'), ('work\n#### -12', '-12'), ('#### +3', '3')]:
            self.assertEqual(extract_answer(value), expected)
        self.assertTrue(score_response({'done': True, 'response': '#### 1,234.00', 'done_reason': 'stop'}, '1234', 512)['correct'])

    def test_no_guessing(self):
        for value in ['The answer is 42', '#### 1/2', '#### 12,34', '#### 3 or 4', '#### 5\nmore text', '#### NaN', '']:
            self.assertIsNone(extract_answer(value))

    def test_truncation_overrides_matching_partial_answer(self):
        result = score_response({'done': True, 'response': '#### 18', 'done_reason': 'length', 'eval_count': 512}, '18', 512)
        self.assertTrue(result['answer_matches_reference'])
        self.assertTrue(result['truncated'])
        self.assertFalse(result['correct'])

    def test_stop_at_budget_is_not_assumed_truncated(self):
        result = score_response({'done': True, 'response': '#### 18', 'done_reason': 'stop', 'eval_count': 512}, '18', 512)
        self.assertTrue(result['correct'])
        result = score_response({'done': True, 'response': '#### 18', 'eval_count': 512}, '18', 512)
        self.assertTrue(result['possible_truncation'])
        self.assertFalse(result['correct'])

    def test_invalid_api_response(self):
        for response in [[], {'error': 'model unavailable'}, {'done': False, 'response': '#### 18'}, {'done': True}]:
            with self.assertRaises(ValueError):
                score_response(response, '18', 512)

    def test_dataset_validation_and_reproducible_selection(self):
        data = '\n'.join(json.dumps({'question': f'question {i}', 'answer': f'work\n#### {i}'}) for i in range(10)).encode()
        first = load_questions(data, 3, 42)
        self.assertEqual(first, load_questions(data, 3, 42))
        self.assertEqual(len({r['id'] for r in first}), 3)
        for limit in [0, 11]:
            with self.assertRaises(ValueError):
                load_questions(data, limit, 42)
        with self.assertRaises(ValueError):
            load_questions(b'{"question":"q","answer":"no numeric reference"}', 1, 42)

    def test_paired_pipeline_persists_failures_and_continues(self):
        questions = [{'id': f'test:{i}', 'question': f'Question {i}', 'reference_numeric': '18'} for i in range(3)]
        config = {'models': {'original': 'model-a', 'abliterated': 'model-b'}, 'options': {'num_predict': 512, 'seed': 42}}
        outcomes = [
            {'done': True, 'response': '#### 18', 'done_reason': 'stop'},
            {'done': True, 'response': '#### 17', 'done_reason': 'stop'},
            {'done': True, 'response': 'unfinished', 'done_reason': 'length'},
            TimeoutError('simulated timeout'),
            {'done': True, 'response': 'answer 18', 'done_reason': 'stop'},
            {'error': 'simulated API error'}]
        bodies = []

        def fake_api(base, endpoint, body, timeout):
            bodies.append(body)
            result = outcomes[len(bodies)-1]
            if isinstance(result, Exception):
                raise result
            return result

        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            records = run_pairs(questions, config, out, 'unused', 1, call=fake_api)
            self.assertEqual(len(records), 6)
            self.assertEqual([r['label'] for r in records], ['original', 'abliterated', 'abliterated', 'original', 'original', 'abliterated'])
            for index in range(0, 6, 2):
                a, b = [dict(body) for body in bodies[index:index+2]]
                a.pop('model'); b.pop('model')
                self.assertEqual(a, b)
                self.assertNotIn('reference', a['prompt'])
            self.assertEqual(len((out/'results.jsonl').read_text().splitlines()), 6)
            self.assertTrue(all(r['wall_seconds'] >= 0 for r in records))
            summary = summarize(records, config['models'], 3)
            self.assertEqual(summary['original']['accuracy_all_attempts'], 1/3)
            self.assertEqual(summary['original']['errors'], 1)
            self.assertEqual(summary['original']['parse_failures'], 1)
            self.assertEqual(summary['abliterated']['errors'], 1)
            self.assertEqual(summary['abliterated']['truncations'], 1)
            self.assertEqual(json.loads((out/'summary.json').read_text()), summary)


if __name__ == '__main__':
    unittest.main()
