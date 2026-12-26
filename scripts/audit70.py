"""Offline single-clip sensitivity study. Python 3.10+, no third-party dependencies."""
import json, sys, math
from pathlib import Path

def cycles(samples, hz, ceiling=105, gap=0):
    phase = prev = low = high = last = None
    for i, t, value in samples:
        if value is None:
            continue
        if last is not None and i != last+1:
            prev = None  # require consecutive observed samples at each extreme
            if (i-last-1)/hz > gap:
                phase = low = high = None
        last = i
        current = 'low' if value <= 50 else 'high' if value >= ceiling else None
        if current and current == prev and current != phase:
            edge = (i-1)/hz
            if current == 'high':
                high = edge if phase == 'low' else None
            else:
                if high is not None and low is not None and min(high-low, edge-high)>=.25 and edge-low<=6:
                    yield low, high, edge
                low, high = edge, None
            phase = current
        prev = current

def score(samples, hz, refs, ceiling, gap):
    events = list(cycles(samples,hz,ceiling,gap))
    k=0
    matches=[]
    for r in refs:
        while k<len(events) and events[k][2]<r['return_s']-.5:
            k+=1
        if k<len(events) and events[k][2]<=r['return_s']+.5:
            matches.append([r['id'],k])
            k+=1
    # Diagnostic association by high time only. Never used for scoring.
    offsets=[dict(id=r['id'],return_minus_draft_s=round(e-r['return_s'],4))
             for _,h,e in events for r in refs if r['start_s']<=h<r['return_s']]
    n=len(matches)
    return dict(high_deg=ceiling,max_missing_seconds=gap,proposals=len(events),matched=n,
                unmatched=len(events)-n,missed=len(refs)-n,absolute_count_error=abs(len(events)-len(refs)),
                draft_precision=n/len(events) if events else None,draft_recall=n/len(refs),
                timing_diagnostic=offsets,events_start_high_return=events,matches_id_event_index=matches)

def audit(d, ref, stride):
    hz=d['source_fps']/stride
    if (d['source_sha256']!=ref['source_sha256'] or d['stride']!=stride or
        abs(d['source_duration']-60.3603)>.001 or abs(d['source_fps']-60000/1001)>.00001):
        raise ValueError('Wrong clip or sampling rate')
    n=len(range(0,3618,stride))
    out=[]
    for side in ['right','left']:
        stream,=[s for s in d['angle_cache'] if s['region']==side+'_shoulder']
        samples=stream['samples']
        if not samples or stream['track_id']!=1:
            raise ValueError('Expected solo track 1')
        last=-1
        values={}
        for i,t,x in samples:
            if not (isinstance(i,int) and last<i<n and abs(t-i/hz)<.001 and (x is None or 0<=x<=180)):
                raise ValueError('Invalid cache')
            last=i
            if x is not None:
                values[i]=x
        detail=[]
        refs=ref['intervals']
        for r in refs:
            grid=range(math.ceil(r['start_s']*hz),math.floor(r['return_s']*hz)+1)
            high=[i for i in grid if values.get(i,-1)>=105]
            detail.append(dict(id=r['id'],missing=sum(i not in values for i in grid),
                        peak=max((values.get(i,-1) for i in grid),default=-1),
                        high_samples=len(high),high_pair=any(i+1 in high for i in high)))
        trials=[score(samples,hz,refs,h,g) for h,g in [(105,0),(90,0),(105,.15),(105,.25),(90,.25)]]
        out.append(dict(stride=stride,side=side,hz=hz,total=n,observed=len(values),
                   excluded_before_angle=n-len(samples),missing_joint=len(samples)-len(values),
                   intervals_with_gap=sum(x['missing']>0 for x in detail),
                   intervals_with_high=sum(x['high_samples']>0 for x in detail),
                   intervals_with_high_pair=sum(x['high_pair'] for x in detail),detail=detail,trials=trials))
    return out

def main(folder):
    ref=json.loads(Path(__file__).with_name('draft.json').read_text())
    report=dict(source_sha256=ref['source_sha256'],reviewed=False,identity_verified=False,
                warning='Draft screen only. Missing frames may hide identity changes. Never merge sides or publish as verified counts.',
                runs=[])
    for s in (4,6):
        report['runs'].extend(audit(json.loads((folder/f'stride{s}.json').read_text()),ref,s))
    print(json.dumps(report,indent=2,allow_nan=False))

if __name__=='__main__':
    main(Path(sys.argv[1]))
