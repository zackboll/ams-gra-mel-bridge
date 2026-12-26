# Linux x86-64 SysV, unstripped provider. Positive modes only.
set pagination off
set disable-randomization off
start
python
import gdb

prefix = 'gige_mel::provider_detail::HostBuffer::'
capacities = {}
events = []
violations = []
published = False

class Observe(gdb.Breakpoint):
    def __init__(self, symbol, event):
        super().__init__(symbol, internal=True)
        self.event = event

    def stop(self):
        global published
        if self.event == 'delivery done':
            published = False
            return False
        # Object identity, never the host allocation address. Nothing leaves
        # the debugger except event kinds and uniquely configured capacities.
        obj = int(gdb.parse_and_eval('$rdi'))
        if self.event == 'init':
            capacities[obj] = int(gdb.parse_and_eval('$rdx'))
        elif self.event == 'publish':
            if published:
                violations.append('second publish before driver completion')
            published = True
        elif self.event == 'getter':
            if published:
                violations.append(self.location)
            return False
        events.append((self.event, capacities.get(obj)))
        return False

Observe('ams_mel_buffer_checkout_delivery_done', 'delivery done')
for symbol, event in [('init', 'init'), ('publish()', 'publish'),
                      ('release()', 'release'), ('unbind()', 'unbind')]:
    Observe(prefix + symbol, event)
for method in ('getBufferAddress', 'getImageAddress', 'getSize', 'getContext', 'getFlags'):
    Observe(prefix + method, 'getter')
end
continue
python
mode = gdb.parameter('args').split()[-1]
first, peer = {'mono8': (53, None), 'mono16': (93, None), 'float32': (197, None),
               'mixed': (93, 197), 'mixed-reversed': (197, 93)}[mode]
init = [('init', first)]
if peer:
    init.append(('init', peer))
expected = init + [('publish', first)]
if peer:
    expected += [('publish', peer), ('release', peer)] * 2
expected += [('release', first)] + [('publish', first), ('release', first)] * 2
expected += [('unbind', first)]
if peer:
    expected += [('publish', peer), ('release', peer), ('unbind', peer)]
exitcode = gdb.parse_and_eval('$_exitcode')
print(f'exit={exitcode}; provider events={events}; getters during callback={violations}')
if events != expected:
    print(f'expected provider events={expected}')
ok = str(exitcode) == '0' and not published and not violations and events == expected
gdb.set_convenience_variable('witness_status', int(not ok))
end
quit $witness_status
