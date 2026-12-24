# Run with --args <Ada example> <recording .so> integers|concurrent.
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

Marker('ams_mel_image_profiles_bounds_probe', internal=True)
prefix = 'gige_mel::provider_detail::HostBuffer::'
getters = ('getBufferAddress() const', 'getImageAddress() const', 'getSize() const')
for name in (*getters, 'release()'):
    ProviderCall(prefix + name, internal=True)
end
continue
python
args = gdb.parameter('args').split()
expected_windows = {'integers': 6, 'concurrent': 7}[args[-1]]
status = int(gdb.parse_and_eval('$_exitcode'))
print(f'exit={status}; bounds windows={windows}; actual provider calls={dict(calls)}; during query={violations}')
ok = (status == 0 and not inside and not violations and windows == expected_windows
      and all(calls[prefix + name] > 0 for name in getters) and calls[prefix + 'release()'] == 8)
gdb.set_convenience_variable('witness_status', int(not ok))
end
quit $witness_status
