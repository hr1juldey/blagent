"""The effort table: every kind starts at its own level, escalates one level per failed check, stops at its cap."""
import pytest
from hitch.smith import effort


def test_extract_starts_off_and_escalates_to_low_only():
    assert effort.effort_for('extract')[0] == 'off'
    assert effort.effort_for('extract', failed_checks=1)[0] == 'low'
    assert effort.effort_for('extract', failed_checks=5)[0] == 'low'
    assert not effort.escalate('extract', 1)


def test_judge_starts_medium_and_reaches_high():
    assert effort.effort_for('judge')[0] == 'medium'
    assert effort.effort_for('judge', failed_checks=1)[0] == 'high'
    assert effort.escalate('judge', 0) and not effort.escalate('judge', 1)


def test_plan_is_always_high_and_never_escalates():
    assert effort.effort_for('plan')[0] == 'high'
    assert not effort.escalate('plan', 0)


def test_request_extra_sets_the_toggle_and_the_effort():
    off = effort.request_extra('extract')
    assert off['chat_template_kwargs'] == {'enable_thinking': False}
    assert 'reasoning_effort' not in off
    high = effort.request_extra('judge', failed_checks=1)
    assert high['chat_template_kwargs'] == {'enable_thinking': True}
    assert high['reasoning_effort'] == 'high'
    no_toggle = effort.request_extra('plan', model_has_toggle=False)
    assert 'chat_template_kwargs' not in no_toggle and no_toggle['reasoning_effort'] == 'high'


def test_unknown_kind_is_refused():
    with pytest.raises(KeyError):
        effort.effort_for('vibes')
