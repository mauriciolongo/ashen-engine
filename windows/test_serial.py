"""In-process backend checks; run through windows/run.py with Python -I -B."""
from functools import lru_cache, partial
from pathlib import Path
import sys
from threading import get_ident
import unittest

import numpy as np

from studio import crew, machine, once, threads


class Crew(unittest.TestCase):
    def test_calls_and_threads_stay_on_the_caller(self):
        caller = get_ident()

        def work(n):
            self.assertEqual(get_ident(), caller)
            return n * 2

        with crew.command():
            self.assertEqual(crew.each(work, iter([3, 1, 2])), [6, 2, 4])
            self.assertEqual(threads.together(work, iter([3, 1, 2])), [6, 2, 4])
        self.assertEqual(crew.hands(), 1)
        self.assertEqual(machine.cores(), 1)
        with machine.held(20) as more:
            self.assertEqual(more, 0)

    def test_flow_is_lazy_and_finishes_one_item_before_the_next(self):
        events = []

        class Work(crew.Work):
            def start(self, item):
                events.append(('start', item))
                return lambda: (events.append(('finish', item)), item + 1)[1]

            def take(self, item, answer):
                events.append(('take', item))
                return answer * 2

        def inputs():
            for n in (3, 5):
                events.append(('input', n))
                yield n

        flow = crew.flow(Work(), inputs())
        self.assertEqual(events, [])
        self.assertEqual(next(flow), 8)
        flow.close()
        self.assertEqual(events, [(part, 3) for part in ('input', 'start', 'finish', 'take')])

    def test_first_failure_is_not_retried_and_names_its_call(self):
        events = []
        wrong = MemoryError('too big')

        def work(item):
            events.append(item)
            if item == 2:
                raise wrong

        bad = (work, 2)
        with self.assertRaises(MemoryError) as caught:
            crew.several(iter([(work, 1), bad, (work, 3)]))
        self.assertIs(caught.exception, wrong)
        self.assertIs(wrong.item, bad)
        self.assertEqual(events, [1, 2])


class Groups(unittest.TestCase):
    def test_group_copy_override_without_agent_cli(self):
        from studio import ways

        post = {'shape': 'box', 'material': 'base'}
        row = {'objects': {'post': post}, 'copies': {'count': 2, 'step': [1, 0, 0]},
               'except': {'1': {'objects': {'post': {'material': 'accent'}}}}}
        flat = ways.lay({'camera': {}, 'objects': {'row': row}})
        self.assertEqual(flat['objects']['row.post'], {'shape': 'box', 'material': 'base'})
        self.assertEqual(flat['objects']['row.1.post'], {'shape': 'box', 'material': 'accent'})
        self.assertEqual(post['material'], 'base')

        from studio import agent
        self.assertEqual(agent.__all__, ['merge'])
        self.assertFalse(hasattr(agent, 'main'))
        self.assertNotIn('studio.film', sys.modules)


class Cache(unittest.TestCase):
    def test_every_and_several_use_once_for_equal_arguments(self):
        made = []

        @once.lasting
        def build(a, *, add):
            made.append(1)
            return {'points': a + add}

        a = np.arange(6)[::2]
        first, again, contiguous = crew.every(partial(build, add=2), [a, np.arange(6)[::2], a.copy()])
        same, = crew.several([(crew.once, partial(build, add=2), a)])
        self.assertIs(first, again)
        self.assertIs(first, same)
        np.testing.assert_array_equal(first['points'], contiguous['points'])
        self.assertEqual(len(made), 2)  # the two input layouts are distinct
        self.assertFalse(first['points'].flags.writeable)
        self.assertTrue(a.flags.writeable)
        self.assertTrue(once.here(once.name(partial(build, add=2), [a]), build))

    def test_callbacks_have_distinct_identities_and_none_is_cached(self):
        def make(value):
            return lambda: value

        def run(callback):
            return callback()

        first, other = make(None), make(2)
        self.assertIsNone(once.once(run, first))
        self.assertTrue(once.here(once.name(run, [first]), run))
        self.assertEqual(once.once(run, other), 2)

    def test_nested_cache_hits_carry_dependencies_and_refresh(self):
        source = [1]
        get = lambda: source[0]
        read = lambda: once.hangs(get)
        build = lambda: once.once(read) + 2
        self.assertEqual(once.once(read), 1)
        self.assertEqual(once.once(build), 3)
        source[0] = 2
        once.fresh()
        self.assertFalse(once.here(once.name(build, ()), build))
        self.assertEqual(once.once(build), 4)
        source[0] = 7
        self.assertEqual(once.once(build), 9)  # stale dependencies are also checked on demand
        self.assertEqual(once.stamp(__file__)[0], Path(__file__).stat().st_size)

    def test_reads_keeps_the_actual_dependency_of_a_reader_hit(self):
        source = [3]
        get = lambda: source[0]

        @once.reads
        @lru_cache
        def reader():
            return once.hangs(get)

        self.assertEqual(reader(), 3)
        source[0] = 4
        value, asked = once.tracked(reader)
        self.assertEqual(value, 3)
        self.assertEqual(asked, {(get, ()): 3})

    def test_whole_is_scoped_and_restored_after_an_exception(self):
        new = lambda: object()
        self.assertIsNot(once.whole(new), once.whole(new))
        self.assertIs(once.whole(new, local=once.once), once.once(new))
        with once.film():
            a = once.whole(new)
            self.assertIs(once.whole(new), a)
            with self.assertRaises(ValueError), once.film():
                self.assertIsNot(once.whole(new), a)
                raise ValueError('nested film')
            self.assertIs(once.whole(new), a)
        with once.film():
            self.assertIsNot(once.whole(new), a)

    def test_byte_cache_eviction_replacement_and_shared_array_size(self):
        value = np.zeros(1024)
        self.assertLess(once.bytes_of([value[::2], value[1::2]]), value.nbytes + 1024)
        room = 2 * once.bytes_of(('a', value))
        cache = once.ByteCache(room)
        for k in 'ab':
            cache.put(k, value)
        self.assertIs(cache.get('a'), value)
        cache.put('c', value)
        self.assertIsNone(cache.get('b'))
        self.assertIs(cache.get('a'), value)
        large = np.zeros(room, 'i8')
        self.assertIs(cache.put('a', large), large)
        self.assertIsNone(cache.get('a'))
        cache.forget('c')
        self.assertEqual(cache.size, 0)

    def test_agreed_uses_stable_local_indices(self):
        lines = once.Agreed('test')
        self.assertEqual([lines.place(line) for line in ('b', 'a', 'b')], [0, 1, 0])
        self.assertEqual(lines.lines, ['b', 'a'])


class Machine(unittest.TestCase):
    def test_real_memory_and_local_metrics(self):
        total, free = machine.memory()
        self.assertGreater(total, 0)
        self.assertLessEqual(0, free)
        self.assertLessEqual(free, total)
        self.assertGreater(machine.affordable(), 0)
        self.assertEqual(machine.share(1), 1)
        self.assertFalse(machine.fits(machine.TEST_ROOM + 1))
        with machine.Machine() as measured, machine.film() as release:
            release()
            self.assertEqual(measured.told()['helpers'], 0)
        self.assertNotIn(measured, machine.Machine.accounts)

    def test_shared_operations_fail(self):
        for call in (crew.elsewhere, crew.serve, once.open_folder, once.post, once.store, machine.seat, machine.ledger):
            with self.subTest(call=call), self.assertRaisesRegex(NotImplementedError, 'Windows serial'):
                call()


if __name__ == '__main__':
    unittest.main()
