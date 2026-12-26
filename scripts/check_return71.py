"""Offline endpoint experiment. No production tracking or threshold changes."""
import json
import sys
from pathlib import Path


def rest(samples, hz, edge):
    """First pair at or below 30 degrees within 0.8s, never crossing a gap."""
    start = round(edge*hz)
    for i in range(start, start+int(.8*hz)):
        a, b = samples.get(i), samples.get(i+1)
        if a is None or b is None or max(a,b)>50:
            break
        if max(a,b)<=30:
            return i/hz
    return None


def compare(samples, hz, events, refs):
    new = [rest(samples,hz,e[2]) for e in events]
    used = set()
    matches = []
    for r in refs:
        for k,t in enumerate(new):
            if k not in used and t is not None and abs(t-r['return_s'])<=.5:
                used.add(k)
                matches.append([r['id'],k])
                break
    return dict(matched=len(used),unresolved=new.count(None),rest_times=new,pairs=matches)


def main(cache, folder):
    import audit70
    ref=json.loads((folder/'draft.json').read_text())
    report=[]
    for stride in (4,6):
        d=json.loads((cache/f'stride{stride}.json').read_text())
        for r in audit70.audit(d,ref,stride):
            s,=[x for x in d['angle_cache'] if x['region']==r['side']+'_shoulder']
            samples={i:a for i,t,a in s['samples']}
            for trial in r['trials']:
                metrics=compare(samples,r['hz'],trial['events_start_high_return'],ref['intervals'])
                report.append(dict(stride=stride,side=r['side'],gap=trial['max_missing_seconds'],
                    high=trial['high_deg'],candidates=trial['proposals'],original_matches=trial['matched'],**metrics))
    print(json.dumps(dict(reviewed=False,identity_verified=False,development_only=True,
                          source_sha256=ref['source_sha256'],comparisons=report),indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
