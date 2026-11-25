import json, sys
with open('spec/tasks.json') as f:
    d = json.load(f)
ids = {t['id'] for t in d['tasks']}
bad = [(t['id'], dep) for t in d['tasks'] for dep in t.get('depends_on', []) if dep not in ids]
print('BAD DEPS:', bad)
removed = {'world-build', 'wave-core'}
still = [t['id'] for t in d['tasks'] if t['id'] in removed]
print('NOT REMOVED:', still)
wh = next(t for t in d['tasks'] if t['id'] == 'wave-hud')
print('wave-hud phase:', wh.get('phase'), 'deps:', wh.get('depends_on'))
print('desc tail:', wh['description'][-60:])
print('phases:', [p['id'] for p in d['phases']])
print('total tasks:', len(d['tasks']))
print('VALID' if not bad and not still else 'ERRORS')
