"""The program agent: a loop that lets a model write and run a measurement program through a shell.
Protocol (as code-vision-bench's simple agent): each reply is one shell command, or LOOK <path> to see a picture,
or DONE. Tested with a scripted client; no model, no shell."""
import pytest
from hitch.smith import program_agent as pa


class Scripted:
    def __init__(self, replies):
        self.replies, self.calls, self.seen = list(replies), 0, []

    def chat(self, messages, **kw):
        self.calls += 1
        self.seen.append([m['role'] for m in messages])
        return self.replies.pop(0), {'completion_tokens': 10 * self.calls, 'completion_tokens_details': {'reasoning': 3}}


class FakeShell:
    def __init__(self):
        self.ran = []

    def run(self, cmd, cwd=None):
        self.ran.append(cmd)
        return 0, 'ok ' + cmd

    def read(self, path):
        return None if 'nope' in path else b'\x89PNG'


def test_the_loop_runs_commands_shows_pictures_and_stops_on_done():
    c, sh = Scripted(['ls /task', 'LOOK /input/initial-00.png', 'python track.py && echo done', 'DONE']), FakeShell()
    r = pa.loop(c.chat, 'model', 'instruction', sh)
    assert r['turns'] == 4 and r['done'] is True and r['completion_tokens'] == 100
    assert sh.ran == ['ls /task', 'python track.py && echo done']
    pictures = [m for m in r['messages'] if m['role'] == 'user' and isinstance(m['content'], list)]
    assert pictures and pictures[0]['content'][0]['type'] == 'image_url'


def test_an_unreadable_picture_is_answered_as_text_not_crashed():
    c, sh = Scripted(['LOOK /nope.png', 'DONE']), FakeShell()
    r = pa.loop(c.chat, 'model', 'instruction', sh)
    assert r['done'] and 'cannot be read' in r['messages'][-1]['content']


def test_the_loop_stops_at_max_turns_without_done():
    c, sh = Scripted(['echo hi'] * 100), FakeShell()
    r = pa.loop(c.chat, 'model', 'instruction', sh, max_turns=5)
    assert r['turns'] == 5 and r['done'] is False and len(sh.ran) == 4   # the third turn was the nudge

def test_the_instruction_carries_the_footage_facts_and_the_artifact_contract():
    text = pa.instruction('trajectory', frames=128, size=(1280, 720), footage='/task/frames', artifact='/work/trajectory.npy')
    assert '128 frames' in text and '1280x720' in text and '/work/trajectory.npy' in text
    assert 'DONE' in text and 'LOOK ' in text and 'classical' in text


def test_qwen_tool_call_syntax_is_understood_as_a_look_or_a_command():
    assert pa.parse_tool_call('<tool_call>\n<function=LOOK>\n<parameter=/input/initial-00.png\n</parameter>\n</function>\n</tool_call>') == ('LOOK', '/input/initial-00.png')
    assert pa.parse_tool_call('<tool_call><function=shell><parameter=python track.py</parameter></function></tool_call>') == ('shell', 'python track.py')
    assert pa.parse_tool_call('python track.py') is None
    c, sh = Scripted(['<tool_call>\n<function=LOOK>\n<parameter=/input/initial-00.png\n</parameter>\n</function>\n</tool_call>', 'DONE']), FakeShell()
    r = pa.loop(c.chat, 'model', 'instruction', sh)
    pictures = [m for m in r['messages'] if m['role'] == 'user' and isinstance(m['content'], list)]
    assert r['done'] and pictures and sh.ran == []


def test_a_stuck_loop_is_nudged_then_stopped():
    same = '<tool_call><function=LOOK><parameter=/a.png</parameter></function></tool_call>'
    c, sh = Scripted([same] * 10), FakeShell()
    r = pa.loop(c.chat, 'model', 'instruction', sh, max_turns=40)
    assert r['turns'] == 6 and r['done'] is False and r['stopped_by'] == 'repeats'
    nudges = [m for m in r['messages'] if m['role'] == 'user' and isinstance(m['content'], str) and 'three forms' in m['content']]
    assert len(nudges) == 1


def test_resume_continues_the_saved_conversation():
    first = Scripted(['echo one'] * 3)
    r1 = pa.loop(first.chat, 'model', 'instruction', FakeShell(), max_turns=3)
    second = Scripted(['echo two', 'DONE'])
    sh = FakeShell()
    r2 = pa.loop(second.chat, 'model', None, sh, max_turns=5, messages=r1['messages'])
    assert r2['done'] and r2['turns'] == 2 and sh.ran == ['echo two']
    assert r2['messages'][:2 * len(r1['messages'])] == r1['messages']      # the old conversation came along
