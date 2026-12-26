"""Offline checks for the public task schema."""
import hashlib
import json
import unittest
import zipfile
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

    def test_shared_inputs(self):
        # Pin each referenced file by its task, workspace name and original bytes.
        records = []
        paths = []
        with zipfile.ZipFile(bench.ROOT / 'dataset' / 'Source_Data.zip') as z:
            entries = [m.filename for m in z.infolist() if not m.is_dir()]
            digests = {n: hashlib.sha256(z.read(n)).hexdigest() for n in entries}
        self.assertEqual(len(entries), 669)
        self.assertEqual(len(set(digests.values())), 669)
        for task in self.tasks:
            mapping = {a['env_path']: a['path'] for a in task['data_assets']}
            self.assertEqual(len(set(name.casefold() for name in mapping)), len(task['data_assets']))
            paths.extend(mapping.values())
            refs = {r for turn in task['turns'] for r in turn['related_tables']}
            for ref in sorted(refs):
                records.append([task['task_id'], ref, digests[mapping[ref]]])
        self.assertTrue(set(paths) <= set(entries))
        self.assertEqual((len(set(paths)), len(set(entries) - set(paths))), (546, 123))
        self.assertEqual((len(paths), len(records)), (669, 322))
        fingerprint = hashlib.sha256(json.dumps(records, ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(fingerprint, '8debf2e22ca8d57b6079081762b5fc5938a87a87a4b611fd9ec4e59e4a90b5d6')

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
