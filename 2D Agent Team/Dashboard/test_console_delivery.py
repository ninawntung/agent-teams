import unittest
from console_delivery import deliver, submission_key


class FakeConsole:
    def __init__(self, busy=False, draft='Ask Codex to do anything', stuck=False):
        self.busy, self.draft, self.stuck = busy, draft, stuck
        self.keys, self.typed = [], []

    def read(self):
        return '\n› ' + self.draft + '\n\nGPT-6.1-Sol\n' + ('tab to queue message' if self.busy else '? for shortcuts')

    def type(self, text):
        self.typed.append(text)
        self.draft = text

    def key(self, key):
        self.keys.append(key)
        if not self.stuck:
            self.draft = 'Ask Codex to do anything'


class DeliveryTests(unittest.TestCase):
    def test_busy_uses_tab_and_reports_queue_not_model_response(self):
        console = FakeConsole(busy=True)
        receipt = deliver(console, 'Labelled test', sleep=lambda _: None)
        self.assertEqual(console.keys, ['tab'])
        self.assertEqual(receipt['state'], 'queued_in_agent')

    def test_idle_uses_enter(self):
        console = FakeConsole()
        self.assertEqual(deliver(console, 'Labelled test', sleep=lambda _: None)['state'], 'submitted')
        self.assertEqual(console.keys, ['enter'])

    def test_preserves_user_draft_even_if_starts_with_write(self):
        console = FakeConsole(draft='Write a new layout for me')
        with self.assertRaisesRegex(ValueError, 'unsent draft'):
            deliver(console, 'Labelled test')
        self.assertEqual(console.typed, [])

    def test_stuck_input_is_not_reported_as_delivered(self):
        with self.assertRaisesRegex(ValueError, 'not confirmed'):
            deliver(FakeConsole(stuck=True), 'Labelled test', sleep=lambda _: None)


if __name__ == '__main__':
    unittest.main()
