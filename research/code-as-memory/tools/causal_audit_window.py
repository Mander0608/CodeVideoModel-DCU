"""Observe the released causal sampler without changing its sampling math."""
import json
import time
from pathlib import Path


def install(core, output, expected_window):
    import torch

    window = int(expected_window)
    assert window >= 1 and core.causal['window'] == window
    original_run, original_stream = core._run, core.stream
    path = Path(str(output) + '.causal.json')
    state = {'completed': False, 'chunk_latents': 5, 'window': window,'history_chunks_max':window-1,
             'evaluations_per_chunk': 4, 'cache_structure': False, 'chunks': []}
    started = [None]
    block_started = [None]
    evaluations = [0]
    calls = [0]

    def save():
        path.write_text(json.dumps(state, indent=2))

    def run(**kwargs):
        plan = kwargs['plan']
        chunk = len(state['chunks'])
        if block_started[0] is None:
            block_started[0] = time.perf_counter()
            print('CAUSAL_CHUNK_START', chunk, flush=True)
        commits = [s[4] for s in plan.segments if s[4] is not None]
        history = sorted({entry for s in plan.segments for entry in s[3]})
        expected = [('clean', j) for j in range(max(0, chunk - (window - 1)), chunk)]
        assert history == expected, (chunk, history, expected)
        assert not commits or commits == [('clean', chunk)], commits
        if commits:
            assert evaluations[0] == 4, evaluations[0]
        else:
            evaluations[0] += 1
        result = original_run(**kwargs)
        calls[0] += 1
        if commits:
            for i in range(torch.cuda.device_count()):
                torch.cuda.synchronize(i)
            cache = plan.cache
            assert len(cache.layers) == len(core.model.transformer_blocks), len(cache.layers)
            wanted = {('clean', j) for j in range(max(0, chunk - (window - 1)), chunk + 1)}
            assert all(set(entries) == wanted for entries in cache.layers.values())
            devices = sorted({str(k.device) for entries in cache.layers.values() for k, v in entries.values()})
            assert all(k.device == v.device for entries in cache.layers.values() for k, v in entries.values())
            event = {'chunk': chunk, 'evaluations': evaluations[0], 'history_chunks': [j for _, j in history],
                     'cached_chunks_after_commit': sorted(j for _, j in wanted), 'cached_layers': len(cache.layers),
                     'cache_devices': devices, 'seconds': time.perf_counter() - block_started[0],
                     'allocated_GiB': [torch.cuda.memory_allocated(i)/2**30 for i in range(torch.cuda.device_count())],
                     'reserved_GiB': [torch.cuda.memory_reserved(i)/2**30 for i in range(torch.cuda.device_count())],
                     'peak_allocated_GiB': [torch.cuda.max_memory_allocated(i)/2**30 for i in range(torch.cuda.device_count())],
                     'elapsed_sampling_seconds': time.perf_counter() - started[0]}
            state['chunks'].append(event)
            save()
            print('CAUSAL_CHUNK_COMPLETE', json.dumps(event), flush=True)
            for i in range(torch.cuda.device_count()):
                with torch.cuda.device(i):
                    torch.cuda.empty_cache()
            evaluations[0] = 0
            block_started[0] = None
        return result

    def stream(*args, **kwargs):
        assert kwargs.get('cache_structure') is False
        assert kwargs.get('exit_index') == 3
        assert core.causal['chunk'] == 5 and core.causal['window'] == window
        assert kwargs.get('window') in (None, window)
        print('CAUSAL_WINDOW_VERIFIED',window,flush=True)
        started[0] = time.perf_counter()
        save()
        try:
            result = original_stream(*args, **kwargs)
            frames = result[0].shape[2]
            assert len(state['chunks']) == (frames + 4) // 5
            assert calls[0] == 5 * len(state['chunks'])
            state.update(completed=True, latent_frames=frames, forward_calls=calls[0],
                         sampling_seconds=time.perf_counter() - started[0],
                         history_window_checks_passed=True, cache_eviction_checks_passed=True)
            save()
            print('CAUSAL_AUDIT_PASSED', flush=True)
            return result
        except Exception as exc:
            state.update(error=repr(exc), forward_calls=calls[0])
            save()
            raise

    core._run, core.stream = run, stream
