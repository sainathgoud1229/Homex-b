# PS2 movement review checkpoint

Step 65 used 120 measured replay frames per configuration. Twelve OpenCV threads delivered 19.30 pairs/s at 792.7% CPU on a one-core scale. One thread delivered 12.82 at 100.1%. Counts matched. These are unpaced in-process measurements. The earlier browser session returned 634 pairs at 7.14 FPS with nine response gaps above 500 ms.

Step 66 replayed one development recording at 640 pixels wide. Both rates yielded one assigned track and zero standard episodes. At 9.99 Hz slow elbow review was disabled. At 14.985 Hz it returned zero reviews. Detection and pose counts matched on 302 shared samples. The longest uninterrupted angle windows were 5.906 and 5.739 seconds. Neither identity stability nor repetition accuracy follows from this result.

The historical unconfirmed bucket includes missing track IDs. The new audit separates missing poses, rejected quality, unassigned tracks, pending confirmation and availability of body-relative points for new reports. Totals count processed person observations after scene exclusions. Counts can exceed frame counts. Existing reports lack this breakdown. The experimental phase audit uses the earlier cached angles and preserves gap boundaries. Its results do not enter movement rates.

Before release, independently label movement intervals and visibility on participant-disjoint recordings. Check crossings and re-entry, report event precision, recall and count error, verify source seeks, saved review decisions and unavailable intervals, and evaluate sustained multi-person webcam performance. Keep private reports and videos outside Git. Preserve the baseline until matched evaluations demonstrate improvement.
