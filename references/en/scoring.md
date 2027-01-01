# Scoring to picture and recutting music

[简体中文](../scoring.md) · [Home](../../README.md) · [Sound design](design.md) · [Beat analysis](tools.md)

## Work back from the picture

Describe the audience's journey in one sentence. For example, “We watch the rider wait for someone else, then finally decide to go first.” Mark the locked duration, dialogue, key actions and end card. Pick two or three moments that deserve a musical response. Decide whether each needs a pickup, a downbeat, a harmonic turn, a pause or the end of a decay. Leave the other cuts free to breathe.

Give an original score one recognizable idea. Try a pattern of short sounds and gaps, a recurring timbre or a swell shaped like a breath. Introduce it on one instrument. Change the register or orchestration when the character commits, then bring it back in miniature at the end. Save the first bass entrance, the widest register or the fastest subdivision for a moment that earns it. Change one element at a time.

## Fit phrases to a fixed duration

At a steady quarter-note pulse, each beat lasts `60 / BPM` seconds. To fit N beats into T seconds, try `60 × N / T` BPM. For whole bars in 4/4, choose a multiple of four beats. Start with a pulse that feels right and absorb small differences with a pickup, rest or decay.

Consider a 30-second sports spot at 25 fps. The rider takes off at 17 seconds and settles at 26. The end card owns the final two seconds. All times are relative to the first frame.

| Time | Musical idea | Picture and sound |
| --- | --- | --- |
| 0–5 s | Introduce sparse short notes and hold the downbeat | Leave room for the buckle and breath. |
| 5–17 s | Four bars at 80 BPM, with light percussion entering halfway | Build speed and keep the final push audible. |
| 17–26 s | Three more bars, wider register and finer subdivisions | Open up at takeoff. Drop the drums during the last bar to prepare the finish. |
| 26–28 s | Stop the pulse and let the harmony decay | Make space for the rider's reaction. |
| 28–30 s | Recall the opening sound with one short gesture | Leave the end card and closing voice-over clear. |

At 80 BPM, each beat takes 0.75 seconds or 18.75 frames at 25 fps. For beat number n starting at zero, calculate `round((start_seconds + n × 60 / BPM) × fps)`. Rounding every interval to 19 frames introduces cumulative drift. Fine-tune audio between picture frames. For changing tempos, follow the performance and actual transients. Listen for half-time and double-time interpretations of the estimated pulse.

## Brief Sound one element at a time

When generation is requested and Sound is available, follow its current instructions. Set each duration separately. Use the timings as creative targets and check the recorded result against picture before delivery.

> **Score, 30 seconds.** Original instrumental in 4/4 around 80 BPM. Open with dry, woody plucks. Establish a steady pulse at five seconds and introduce soft, short drums. At 17 seconds, let wide strings bloom for the first time, keeping the center clear for speech. Stop the pulse at 26 seconds. In the last two seconds, gently recall the opening timbre and let the tail finish. Bright, restrained and moving forward. No vocals or production effects.

> **Foley, 2 seconds.** Close perspective on one ski boot buckle. A brief quiet lead-in, a small squeeze and a single crisp metal lock around half a second. Let a short ring decay into silence. Clean, dry recording without music, voices or wind.

For instrumental changes, check Sound's current settings and describe each section in non-overlapping time ranges using `sections`. Keep a consistent palette through the cuts. Prefer editing or extending one take when continuity matters. Round the requested duration to the generator's supported precision, then recheck the first frame, final decay and all important transients against the actual timeline.

Use original stems when available. Independently generated layers can differ in key, tempo and pickup. Check them together before relying on them in a mix.

## Recut an existing track

1. Listen to the supplied recording. Mark pickups, phrase endings, fills, harmonic arrivals and sustained tails. Place the ending first and work backward from the climax. To shorten, remove a repeated phrase and listen through at least a full phrase on either side.
2. Within one piece, match beat position and bass movement. If a drum attack loses definition, solo the join and shorten the overlap or offset the repeated attacks. Preserve a sustained tail on another track under the next pickup.
3. Between two tracks, look for a shared timbre or a production sound. If the keys clash, finish the first melody, bridge with location sound and introduce the new bass later. Avoid competing drum and bass parts.
4. Match the original's listening level. Can you keep tapping through the edit? Are the words and phrases intact, speech clear and the ending complete? If a smooth transition weakens a reveal, compare it with a deliberate pause.
