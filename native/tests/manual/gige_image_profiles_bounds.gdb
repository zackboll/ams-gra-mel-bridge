# Run with --args <Ada example> <recording .so> <delivering mode>.
# The provider DSO must retain local symbols. No breakpoints in bridge code.
set pagination off
set disable-randomization off
# Stop at main after the loader has mapped the recording and provider DSOs.
start
python
import collections
import gdb

windows = 0
inside = False
violations = []
calls = collections.Counter()
buffers = {}
allocations = []
releases = []

class Marker(gdb.Breakpoint):
    def stop(self):
        global inside, windows
        # Linux x86-64 SysV: first integer parameter to the C marker.
        entering = int(gdb.parse_and_eval('$edi'))
        if entering not in (0, 1) or bool(entering) == inside:
            violations.append('unbalanced bounds marker')
        inside = bool(entering)
        windows += not inside
        return False

class ProviderCall(gdb.Breakpoint):
    def stop(self):
        calls[self.location] += 1
        if inside:
            violations.append(self.location)
        return False

class BufferInit(ProviderCall):
    def stop(self):
        super().stop()
        # Linux x86-64 SysV: this, address, capacity. Keep only object identity
        # and capacity; do not read or print any application storage pointer.
        owner = int(gdb.parse_and_eval('$rdi'))
        capacity = int(gdb.parse_and_eval('$rdx'))
        buffers[owner] = capacity
        allocations.append(capacity)
        return False

class BufferReturn(ProviderCall):
    def stop(self):
        super().stop()
        releases.append(buffers.get(int(gdb.parse_and_eval('$rdi'))))
        return False

Marker('ams_mel_image_profiles_bounds_probe', internal=True)
prefix = 'gige_mel::provider_detail::HostBuffer::'
getters = ('getBufferAddress() const', 'getImageAddress() const', 'getSize() const')
for name in getters:
    ProviderCall(prefix + name, internal=True)
BufferInit(prefix + 'init', internal=True)
BufferReturn(prefix + 'release()', internal=True)
end
continue
python
args = gdb.parameter('args').split()
mode = args[-1]
if mode == 'integers':
    expected_allocations, expected_releases, expected_windows = [79, 93], [79]*4 + [93]*4, 6
elif mode == 'mono-control':
    expected_allocations, expected_releases, expected_windows = [93], [93]*4, 3
else:
    pair = {'mono-pair': (93, 109), 'concurrent': (181, 197), 'mixed': (93, 197)}
    a, b = pair[mode.removesuffix('-reversed')]
    if mode.endswith('-reversed'):
        a, b = b, a
    expected_allocations, expected_releases, expected_windows = [a, b], [b]*2 + [a]*4 + [b]*2, 7
status = int(gdb.parse_and_eval('$_exitcode'))
print(f'exit={status}; bounds windows={windows}; actual provider calls={dict(calls)}; during query={violations}')
print(f'Buffer capacities at init={allocations}; at release={releases}')
ok = (status == 0 and not inside and not violations and windows == expected_windows
      and all(calls[prefix + name] > 0 for name in getters)
      and allocations == expected_allocations and releases == expected_releases)
gdb.set_convenience_variable('witness_status', int(not ok))
end
quit $witness_status
