import pytest
from openvals.core.inference_probe import InferenceProbeManager, ProbeError


class Model:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.calls = []

    def generate(self, prompt):
        self.calls.append(prompt)
        output = next(self.outputs)
        if isinstance(output, Exception):
            raise output
        return output


def test_three_independent_calls():
    model = Model(['A', 'B', 'A'])
    batch = InferenceProbeManager(model).collect('question')
    assert model.calls == ['question'] * 3
    assert batch.outputs == ('A', 'B', 'A')
    assert batch.primary.output == 'A'
    assert batch.generation_calls == 3
    assert all(p.latency_ms >= 0 for p in batch.probes)
    assert batch.total_latency_ms == sum(p.latency_ms for p in batch.probes)


@pytest.mark.parametrize('bad', ['', '  ', None, 42, ' ERROR: unavailable', TimeoutError('timeout')])
def test_fail_fast(bad):
    model = Model(['A', bad, 'C'])
    with pytest.raises(ProbeError) as caught:
        InferenceProbeManager(model).collect('question')
    assert caught.value.attempt == 2
    assert caught.value.completed == 1
    assert len(model.calls) == 2


@pytest.mark.parametrize('runs', [0, 1, -1, True, 2.5])
def test_invalid_budget(runs):
    with pytest.raises(ValueError):
        InferenceProbeManager(Model([]), runs=runs)


@pytest.mark.parametrize('prompt', ['', ' ', None])
def test_invalid_prompt(prompt):
    model = Model([])
    with pytest.raises(ValueError):
        InferenceProbeManager(model).collect(prompt)
    assert not model.calls


def test_custom_budget():
    model = Model(['A'] * 5)
    assert InferenceProbeManager(model, runs=5).collect('q').generation_calls == 5
