# Step 71 • Live session accounting and front raises

The movement WebSocket now records the processed frame count after each successful movement update, even if the socket closes before the normal return. This is a processing count. Browser delivery is measured separately. Interrupted sessions do not acquire a completed movement report from this change.

## Experimental evaluation

The analysis is isolated from live and uploaded movement decisions. On a single 60.36 second development video the original consecutive rule produced zero cycles at both rates. The offline analysis kept Step 70 proposals, high angles and ±0.50 s matching fixed. It compared the original 50° return against the first pair at or below 30° within 0.8 seconds of that return. The endpoint search stops on any missing sample or reversal above 50°. Earlier gaps remain possible within the candidate. These are observed-angle proxies.

| Rate and side | High / maximum missing time | Proposals | Original matches | Revised matches | Unresolved returns |
|---|---|---:|---:|---:|---:|
| 14.985 right | 90° / 250 ms | 12 | 6 | 11 | 1 |
| 14.985 left | 90° / 250 ms | 12 | 5 | 10 | 1 |
| 9.990 right | 90° / 250 ms | 12 | 7 | 11 | 1 |
| 9.990 left | 90° / 250 ms | 11 | 6 | 7 | 0 |

The 25 draft visual intervals were used for development. Matches are provisional. Both rates sample the same video and each side estimates the same movement. Do not sum rows. The best row still missed 14 draft intervals. The 250 ms allowance can cross ambiguous or unconfirmed observations. Keep it disabled for production. No identity or general accuracy claim is supported.

## Release checks

- Finalize return definitions and human labels independently. Measure count error, precision and recall on participant-disjoint videos, including stillness, partial raises and occlusion.
- Verify per-frame identity and rejection reasons before allowing any recovery across missing observations. Recheck crossings and re-entry.
- The current live movement mode stops at 90 seconds. Test sustained multi-person capture, recovery, resource use and frame gaps before advertising long-session support.
- Confirm uploaded and live reports, replay, saved review decisions and unavailable intervals. Keep private videos, labels and local exports out of Git.
