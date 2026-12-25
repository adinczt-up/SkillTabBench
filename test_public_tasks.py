"""Offline checks for the public task schema."""
import unittest
import benchmark as bench


class PublicTasks(unittest.TestCase):
    def setUp(self):
        self.tasks = bench.read(bench.ROOT / 'dataset' / 'tasks.json')

    def test_public(self):
        counts = bench.validate(self.tasks, strict=True)
        self.assertEqual((counts['tasks_or_dialogues'], counts['turns']), (134, 560))
        annotations = bench.read(bench.ROOT / 'dataset' / 'derived_annotations.json')
        self.assertCountEqual([a['task_id'] for a in annotations], [t['task_id'] for t in self.tasks])
        for entry in self.tasks + annotations:
            self.assertFalse({'source_pattern', 'dag_type', 'dag_candidate', 'dag_basis',
                              'authoring_source', 'provenance', 'task_difficulty_candidate'} & entry.keys())

    def test_invalid_optional_fields(self):
        for key, value in [('provenance', 'unknown'), ('dag_type', 'unknown'),
                           ('required_tables', []), ('question_edges', [['a', 'b']]),
                           ('difficulty_axes', {}), ('table_features', {})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                bench.validate([{**self.tasks[0], key: value}], strict=True)

    def test_unknown_file(self):
        self.tasks[0]['turns'][0]['related_tables'] = ['not-in-workspace.csv']
        with self.assertRaisesRegex(ValueError, 'invalid related tables'):
            bench.validate(self.tasks, strict=True)

    def test_annotation_join(self):
        labels = bench.read(bench.ROOT / 'dataset' / 'annotations.json')
        self.assertEqual(labels, [dict(task_id=t['task_id'], **t['annotation']) for t in self.tasks])
        screens = {x['task_id']: x for x in bench.read(bench.ROOT / 'dataset' / 'derived_annotations.json')}
        for task in self.tasks:
            levels = bench.difficulty_levels(task)
            self.assertEqual(levels['table'], screens[task['task_id']]['table_difficulty_screen'])

    def test_ablation_requires_labels(self):
        for task in self.tasks:
            task.pop('annotation')
        with self.assertRaisesRegex(ValueError, 'difficulty_axes'):
            bench.score(self.tasks, [], 3, None, difficulty_ablation=True)
