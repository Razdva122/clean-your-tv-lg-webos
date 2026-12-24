"""Desktop adapters must preserve CLI choices, cancellation and secret privacy."""
import ipaddress
import queue
import threading
import unittest
from unittest.mock import Mock, patch
from cytv import discovery, prompts
from cytv.desktop import DesktopConsole, Prompt, Channel


class DesktopTests(unittest.TestCase):
    def test_extended_search_requires_a_network_choice_and_keeps_ssdp_results(self):
        network = ipaddress.IPv4Interface('10.2.1.1/24')
        living = {'name': 'Living', 'host': '10.2.1.2'}
        extra = {'name': 'LG webOS TV', 'host': '10.2.1.3'}
        ssdp = Mock(return_value=[living])
        with patch.object(discovery, 'extended_networks', return_value={network: []}), \
             patch.object(discovery, 'extended_search', return_value=[dict(extra, host=living['host']), extra]) as scan:
            prompts_seen = []
            channel = Channel(lambda name, value: prompts_seen.append(value) if name == 'prompt' else None)
            for choice in ('/extended', '0', '/extended', '1', '2'):
                channel.answer(choice)
            channel.answer(None)
            self.assertEqual(prompts.tv_address(channel.ask, channel.console, ssdp), extra['host'])
            ssdp.assert_called_once()
            scan.assert_called_once_with(network)
            self.assertEqual(prompts_seen[1].label, 'Extended search')
            self.assertEqual(prompts_seen[1].options, [('1', '10.2.1.0/24', '10.2.1.1')])
            self.assertEqual(prompts_seen[-1].options[:2], [('1', 'Living', living['host']),
                                                            ('2', extra['name'], extra['host'])])

    def test_extended_search_does_not_run_automatically_or_without_discovery(self):
        manual_ip = '10.1.1.3'
        with patch.object(discovery, 'extended_networks', return_value={}) as inventory, \
             patch.object(discovery, 'extended_search') as scan:
            console = DesktopConsole(lambda *event: None)
            for values, search, write in [
                    ([manual_ip], lambda: [], console),
                    (['/extended', manual_ip], None, console),
                    (['/extended', manual_ip], lambda: [], lambda _: None)]:
                self.assertEqual(prompts.tv_address(Mock(side_effect=values), write, search), manual_ip)
            inventory.assert_not_called()
            self.assertEqual(prompts.tv_address(Mock(side_effect=['/extended', manual_ip]), console, lambda: []),
                             manual_ip)
            inventory.assert_called_once()
            scan.assert_not_called()

    def test_error_events_are_distinct_from_progress(self):
        events = []
        console = DesktopConsole(lambda *event: events.append(event))
        console.error('Could not complete this step', heading=True)
        console.error('Failure details')
        console('Normal progress')
        self.assertEqual(events, [('error-heading', 'Could not complete this step'),
                                  ('error', 'Failure details'), ('text', 'Normal progress')])

    def test_semantic_output_keeps_long_diagnostic_path_intact(self):
        events = []
        console = DesktopConsole(lambda *event: events.append(event))
        path = '/some very long folder/' + 'a' * 100 + '.json'
        console.heading('Attach this diagnostic report')
        console.raw(path)
        self.assertEqual(events[-1], ('text', path))
        self.assertEqual(events[0], ('heading', 'Attach this diagnostic report'))

    def test_choice_values_include_zero_and_recommended_default(self):
        prompt = Prompt('TV number [1]: ', [('1', 'Living room', '192.168.1.2'), ('0', 'Add another TV', '')])
        self.assertEqual(prompt.kind, 'choice')
        self.assertEqual(prompt.default, '1')
        self.assertEqual(prompt.options[-1][0], '0')

    def test_destructive_default_is_no(self):
        self.assertEqual(Prompt('Continue [y/N]: ').default, 'n')
        self.assertEqual(Prompt('Connect and remember this TV? [Y/n]: ').default, 'y')

    def test_password_never_becomes_choice(self):
        self.assertEqual(Prompt('Password: ', [('1', 'old option', '')], secret=True).kind, 'secret')

    def test_chooser_auto_advance_uses_one_prompt_and_leaves_the_press_unanswered(self):
        events = []
        def emit(kind, value):
            events.append((kind, value))
        channel = Channel(emit)
        selected = Mock(side_effect=[False, True])
        with patch.object(channel.answers, 'get', side_effect=[queue.Empty, queue.Empty, 'selected']):
            self.assertTrue(channel.console.wait_for_chooser(selected))
        self.assertEqual([kind for kind, _ in events], ['prompt', 'chooser-selected'])
        self.assertIs(events[0][1], events[1][1])
        self.assertEqual(selected.call_count, 2)

    def test_chooser_later_or_close_wins_even_during_readback(self):
        for value in ('later', None):
            channel = Channel(lambda *event: None)
            def selected():
                channel.answer(value)
                return True
            get = channel.answers.get
            with patch.object(channel.answers, 'get', side_effect=lambda **kw: get(timeout=0)):
                self.assertFalse(channel.wait_for_chooser(selected))
            self.assertTrue(channel.answers.empty())

    def test_chooser_pauses_then_allows_a_retry_or_later(self):
        channel = Channel(Mock())
        selected = Mock(return_value=False)
        with patch.object(channel.answers, 'get', side_effect=[queue.Empty] * 60 + ['retry', 'later']):
            self.assertFalse(channel.wait_for_chooser(selected))
        self.assertEqual([call.args[0] for call in channel.emit.call_args_list],
                         ['prompt', 'chooser-paused', 'prompt'])
        self.assertEqual(selected.call_count, 60)

    def test_cancel_unblocks_waiting_worker(self):
        events, outcome = queue.Queue(), []
        channel = Channel(lambda *event: events.put(event))
        def run():
            try:
                channel.ask('TV IP address: ')
            except EOFError:
                outcome.append('cancelled')
        worker = threading.Thread(target=run)
        worker.start()
        self.assertEqual(events.get(timeout=2)[0], 'prompt')
        channel.answer(None)
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(outcome, ['cancelled'])

    def test_choices_do_not_leak_to_next_prompt(self):
        events = queue.Queue()
        channel = Channel(lambda *event: events.put(event))
        channel.console.option(1, 'Root')
        channel.answer('1')
        self.assertEqual(channel.ask('Edition [1]: '), '1')
        channel.answer('secret')
        self.assertEqual(channel.secret('Password: '), 'secret')
        prompts = []
        while not events.empty():
            event = events.get_nowait()
            if event[0] == 'prompt':
                prompts.append(event[1])
        self.assertEqual(prompts[1].options, [])
        self.assertNotIn('secret', repr(prompts))
