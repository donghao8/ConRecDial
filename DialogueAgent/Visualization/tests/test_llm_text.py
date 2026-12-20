"""Offline tests. No provider, model credentials or V2.12 runtime needed."""
import copy
import json
import unittest
from unittest.mock import Mock

from scripts.llm_text import realize


class SurfaceRealization(unittest.TestCase):
    def setUp(self):
        self.data = {
            'id': 'secret-id', 'history': ['secret-history'], 'outcome': 'accepted',
            'disclosure': 3, 'slot': 'duration', 'value': 90,
            'candidates': [{'id': 'secret-candidate', 'title': 'Film A', 'directors': ['Pat Lee']}],
            'offers': [{'id': 'secret-candidate', 'turn': 4}],
            'decisions': [{'actual': {'id': 'secret-candidate'}}],
            'turns': [
                {'role': 'user', 'text': 'Any movie ideas?', 'private': 'secret-trace'},
                {'role': 'recommender', 'text': 'Any special requests?'},
                {'role': 'user', 'text': 'No more than 90 minutes, please.'},
                {'role': 'recommender', 'text': 'Try “Film A”. It runs 59 minutes. Pat Lee directed it.'},
                {'role': 'user', 'text': 'Sounds good, I’m on board.'},
            ],
        }
        self.reply = {'turns': [{'role': t['role'], 'text': t['text']} for t in self.data['turns']]}

    def test_one_request_public_fields_only(self):
        original = copy.deepcopy(self.data)
        config = {'key': 'secret-key'}
        result = copy.deepcopy(self.reply)
        result['turns'][0]['text'] = 'Got a film in mind?'
        result['turns'][2]['text'] = 'I only have 90 minutes.'
        result['turns'][3]['text'] = 'How about “Film A”. It’s 59 minutes. Pat Lee directed it.'
        result['turns'][4]['text'] = "Great, let's watch it!"
        call = Mock(return_value=json.dumps(result))
        output = realize(self.data, config, call)
        call.assert_called_once()
        conf, system, prompt = call.call_args.args
        self.assertIs(conf, config)
        self.assertNotIn('secret-', system + prompt)
        self.assertEqual(json.loads(prompt), self.reply)
        self.assertEqual(output, result['turns'])
        self.assertEqual(self.data, original)
        self.assertIsNot(output[1], self.data['turns'][1])

    def reject(self, raw):
        with self.assertRaises(ValueError) as exc:
            realize(self.data, {}, Mock(return_value=raw))
        self.assertNotIn('secret', str(exc.exception))

    def test_bad_shape_and_untrusted_text(self):
        turns = self.reply['turns']
        for raw in (None, 'secret', '[]', '{"turns":[],"turns":[]}', 'x'*70000,
                    json.dumps({'turns': turns[:-1]}), json.dumps({'turns': turns, 'extra': 'secret'}),
                    json.dumps({'turns': [{'role': 'assistant', 'text': 'secret'}] + turns[1:]}),
                    json.dumps({'turns': [{**turns[0], 'log': 'secret'}] + turns[1:]})):
            with self.subTest(value=type(raw)):
                self.reject(raw)

    def test_fact_and_intent_changes(self):
        for index, bad in (
            (0, ''), (0, ' \n '), (0, 'A\nsecret?'), (0, 'secret https://example.org?'),
            (0, '<b>secret</b>?'), (0, None), (0, 'secret\u202e?'),
            (0, 'Any ideas for a movie with English subtitles?'),
            (0, 'Any special requests?'), (0, 'Any movies on Netflix for my family?'),
            (0, 'Any ideas for a 90 minute movie?'), (2, 'No more than 120 minutes.'),
            (2, 'At least 90 minutes.'), (2, '90 minutes or longer.'), (2, 'At most 90 hours.'),
            (3, 'Try “Film B”. It runs 59 minutes. Pat Lee directed it.'),
            (3, 'Try “Film A”. It runs 59 minutes. John Smith directed it.'),
            (3, 'Try “Film A”. It runs 60 minutes. Pat Lee directed it.'),
            (4, 'No thanks. I will pass.'),
        ):
            with self.subTest(index=index, bad=bad):
                result = copy.deepcopy(self.reply)
                result['turns'][index]['text'] = bad
                self.reject(json.dumps(result))

    def test_decline_cannot_become_acceptance(self):
        self.data['outcome'] = 'declined'
        self.data['turns'][-1]['text'] = 'No thanks. I will pass.'
        self.reject(json.dumps(self.reply))

    def test_copy_unchanged_and_preserve_legacy_punctuation(self):
        self.data['turns'][3]['text'] += ' They\x92ll find a way.'
        self.reply['turns'][3]['text'] = self.data['turns'][3]['text']
        self.assertEqual(realize(self.data, {}, lambda _c, _s, p: p), self.reply['turns'])


if __name__ == '__main__':
    unittest.main()
