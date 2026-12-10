"""Reset integration checks: real temporary Git repositories, simulated GitHub."""
import copy
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import demo_state as demo


class DemoResetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'work'
        self.root.mkdir()
        self.remote = Path(self.temp.name) / 'remote.git'
        self.real_run = demo.run
        self.git('init', '-b', 'main')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Reset Test')
        self.git('config', 'core.autocrlf', 'false')
        self.git('config', 'commit.gpgsign', 'false')
        self.write('.gitignore', 'recordings/\n')
        self.write('tracked.txt', 'initial\n')
        self.git('add', '-A')
        self.git('commit', '-m', 'Initial')
        self.git('init', '--bare', str(self.remote))
        self.git('remote', 'add', 'origin', str(self.remote))
        self.git('push', '-u', 'origin', 'main')
        self.initial = self.git('rev-parse', 'HEAD')
        self.github = {'1': {'number': 1, 'title': 'Existing', 'body': 'Original',
                            'state': 'open', 'labels': [{'name': 'risk'}],
                            'milestone': {'number': 3}, 'assignees': [{'login': 'owner'}]}}
        self.comments = {'1': {'10': 'Original comment'}}
        self.project = {'1': {'id': 'item1', 'content_id': 'issue1', 'fields': {
            'status': {'singleSelectOptionId': 'todo'},
            'release': {'singleSelectOptionId': 'v01'},
            'target': {'date': '2027-01-11'}}}}
        self.fail_command = None
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(demo, 'run', side_effect=self.command))

    def git(self, *args):
        return self.real_run(self.root, 'git', *args)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def command(self, root, *args, data=None, env=None):
        if self.fail_command and args[:len(self.fail_command)] == self.fail_command:
            raise RuntimeError('Injected failure')
        if args[0] != 'gh':
            return self.real_run(root, *args, data=data, env=env)
        if args[1:3] == ('repo', 'view'):
            return 'test/demo'
        if args[1:3] == ('issue', 'delete'):
            del self.github[args[3]]
            self.comments.pop(args[3], None)
            return ''
        self.assertEqual(args[1], 'api')
        endpoint = args[2]
        if endpoint == 'graphql':
            request = json.loads(data)
            query, variables = request['query'], request.get('variables', {})
            if 'query' in query:
                nodes = []
                for number, item in self.project.items():
                    values = []
                    for field, value in item['fields'].items():
                        values.append({'field': {'id': field, 'name': {
                            'status': 'Status', 'release': 'Release', 'target': 'Target date',
                            'start': 'Start date'}[field]},
                            **({'optionId': value['singleSelectOptionId']} if 'singleSelectOptionId' in value else value)})
                    nodes.append({'id': item['id'], 'content': {'id': item['content_id'],
                        'number': int(number), 'repository': {'nameWithOwner': 'test/demo'}},
                        'fieldValues': {'nodes': values}})
                return json.dumps({'data': {'node': {'items': {'nodes': nodes,
                    'pageInfo': {'hasNextPage': False, 'endCursor': None}}}}})
            arguments = variables['input']
            item_id = arguments.get('itemId')
            key = next((n for n, i in self.project.items() if i['id'] == item_id), None)
            if 'deleteProjectV2Item' in query:
                del self.project[key]
            elif 'clearProjectV2ItemFieldValue' in query:
                self.project[key]['fields'].pop(arguments['fieldId'], None)
            elif 'updateProjectV2ItemFieldValue' in query:
                self.project[key]['fields'][arguments['fieldId']] = arguments['value']
            else:
                self.fail('Unexpected GraphQL mutation: ' + query)
            return json.dumps({'data': {'result': {}}})
        if '--paginate' in args:
            if '/comments?' in endpoint:
                number = endpoint.split('/')[4]
                items = [{'id': int(k), 'body': v} for k, v in self.comments[number].items()]
            else:
                items = list(self.github.values())
            return json.dumps([items])
        method = args[args.index('--method') + 1]
        payload = json.loads(data) if data else None
        number = endpoint.rsplit('/', 1)[1]
        if '/issues/comments/' in endpoint:
            comments = next(c for c in self.comments.values() if number in c)
            if method == 'DELETE':
                del comments[number]
            else:
                comments[number] = payload['body']
        else:
            issue = self.github[number]
            for key, value in payload.items():
                if key == 'labels':
                    value = [{'name': name} for name in value]
                elif key == 'assignees':
                    value = [{'login': name} for name in value]
                elif key == 'milestone':
                    value = {'number': value} if value is not None else None
                issue[key] = value
        return '{}'

    def simulate_demo(self, publish=True):
        self.write('tracked.txt', 'demo\n')
        self.write('docs/meetings/demo.md', 'new notes\n')
        self.github['1'].update(title='Changed', body='Updated', state='closed', labels=[])
        self.comments['1'] = {'10': 'Edited', '11': 'Demo comment'}
        self.github['2'] = {'number': 2, 'title': 'New demo issue', 'body': '',
                            'state': 'open', 'labels': [], 'milestone': None, 'assignees': []}
        self.comments['2'] = {}
        if publish:
            self.git('add', '-A')
            self.git('commit', '-m', 'Demo')
            self.git('push')
        demo.finish(self.root)

    def test_reset_restores_dirty_baseline_and_issues_with_normal_push(self):
        self.write('tracked.txt', 'staged before demo\n')
        self.git('add', 'tracked.txt')
        self.write('tracked.txt', 'unstaged before demo\n')
        self.write('untracked.txt', 'preexisting untracked\n')
        self.write('recordings/audio.wav', 'recording stays')
        staged = self.git('show', ':tracked.txt')
        before_issues = copy.deepcopy(self.github)
        demo.begin(self.root)
        self.assertEqual(self.git('show', ':tracked.txt'), staged)
        self.simulate_demo()
        demo_head = self.git('rev-parse', 'HEAD')
        demo.reset(self.root)
        self.assertEqual((self.root / 'tracked.txt').read_text(), 'unstaged before demo\n')
        self.assertEqual((self.root / 'untracked.txt').read_text(), 'preexisting untracked\n')
        self.assertEqual((self.root / 'recordings/audio.wav').read_text(), 'recording stays')
        self.assertFalse((self.root / 'docs/meetings/demo.md').exists())
        self.assertEqual(self.github, before_issues)
        self.assertEqual(self.comments, {'1': {'10': 'Original comment'}})
        self.assertEqual(self.git('rev-parse', 'HEAD^'), demo_head)
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'origin/main'))
        self.assertFalse(demo.snapshot_path(self.root).exists())

    def test_uncommitted_plan_note_is_removed(self):
        demo.begin(self.root)
        self.write('docs/meetings/proposed.md', 'not committed')
        demo.finish(self.root)
        demo.reset(self.root)
        self.assertFalse((self.root / 'docs/meetings/proposed.md').exists())
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.initial)

    def test_dry_run_changes_nothing(self):
        demo.begin(self.root)
        self.simulate_demo()
        head = self.git('rev-parse', 'HEAD')
        github = copy.deepcopy(self.github)
        demo.reset(self.root, dry_run=True)
        self.assertEqual(self.git('rev-parse', 'HEAD'), head)
        self.assertEqual(self.github, github)
        self.assertTrue((self.root / 'docs/meetings/demo.md').exists())
        self.assertTrue(demo.snapshot_path(self.root).exists())

    def test_missing_baseline_and_wrong_branch_are_rejected(self):
        with self.assertRaisesRegex(RuntimeError, 'No saved'):
            demo.reset(self.root)
        demo.begin(self.root)
        self.git('checkout', '-b', 'other')
        with self.assertRaisesRegex(RuntimeError, 'Return to branch'):
            demo.reset(self.root)
        with self.assertRaisesRegex(RuntimeError, 'belongs to'):
            demo.begin(self.root)

    def test_post_demo_edits_and_missing_upstream_block_before_mutation(self):
        demo.begin(self.root)
        self.simulate_demo()
        github = copy.deepcopy(self.github)
        self.write('later.txt', 'protect me')
        with self.assertRaisesRegex(RuntimeError, 'Files changed'):
            demo.reset(self.root)
        (self.root / 'later.txt').unlink()
        self.github['1']['body'] = 'Later external edit'
        with self.assertRaisesRegex(RuntimeError, 'changed after'):
            demo.reset(self.root)
        self.github = github
        self.git('branch', '--unset-upstream')
        with self.assertRaises(RuntimeError):
            demo.reset(self.root)
        self.assertIn('2', self.github)
        self.assertTrue((self.root / 'docs/meetings/demo.md').exists())

    def test_commit_and_push_failures_retain_baseline_and_can_retry(self):
        demo.begin(self.root)
        self.simulate_demo()
        for command in [('git', 'commit'), ('git', 'push')]:
            self.fail_command = command
            with self.assertRaisesRegex(RuntimeError, 'Injected'):
                demo.reset(self.root)
            self.assertTrue(demo.snapshot_path(self.root).exists())
        self.fail_command = None
        demo.reset(self.root)
        self.assertFalse(demo.snapshot_path(self.root).exists())
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'origin/main'))

    def test_restore_milestone_and_assignees(self):
        demo.begin(self.root)
        self.github['1']['milestone'] = {'number': 4}
        self.github['1']['assignees'] = []
        demo.finish(self.root)
        demo.reset(self.root)
        self.assertEqual(self.github['1']['milestone'], {'number': 3})
        self.assertEqual(self.github['1']['assignees'], [{'login': 'owner'}])

    def test_restore_roadmap_values_and_remove_new_item(self):
        before = copy.deepcopy(self.project)
        demo.begin(self.root)
        self.simulate_demo()
        self.project['1']['fields'] = {'status': {'singleSelectOptionId': 'done'},
                                     'release': {'singleSelectOptionId': 'v02'},
                                     'start': {'date': '2026-12-21'}}
        self.project['2'] = {'id': 'item2', 'content_id': 'issue2', 'fields': {}}
        demo.finish(self.root)
        demo.reset(self.root)
        self.assertEqual(self.project, before)
        self.assertNotIn('2', self.github)

    def test_post_demo_roadmap_edit_blocks_reset(self):
        demo.begin(self.root)
        self.simulate_demo()
        self.project['1']['fields']['release'] = {'singleSelectOptionId': 'v02'}
        demo.finish(self.root)
        self.project['1']['fields']['target'] = {'date': '2027-02-01'}
        with self.assertRaisesRegex(RuntimeError, 'Project'):
            demo.reset(self.root)
        self.assertIn('2', self.github)

    def test_partial_github_reset_can_retry_without_losing_baseline(self):
        demo.begin(self.root)
        self.simulate_demo()
        self.fail_command = ('gh', 'api', 'repos/test/demo/issues/comments/10')
        with self.assertRaisesRegex(RuntimeError, 'Injected'):
            demo.reset(self.root)
        self.assertTrue(demo.snapshot_path(self.root).exists())
        self.fail_command = None
        demo.reset(self.root)
        self.assertEqual(self.github['1']['title'], 'Existing')
        self.assertEqual(self.comments['1'], {'10': 'Original comment'})
        self.assertNotIn('2', self.github)


if __name__ == '__main__':
    unittest.main()
